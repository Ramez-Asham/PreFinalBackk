# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from rest_framework.permissions import IsAuthenticated

# from emergency.models import Incident
# from users.models import User
# from shared.utils import send_push_notification


# class EmergencyAlertView(APIView):
#     """POST /api/emergency/ — trigger an SOS alert automatically via location."""
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         data = request.data
#         target_id = data.get('parent_id') or data.get('target_id')
#         location = data.get('location')

#         if not location or not isinstance(location, list) or len(location) != 2:
#             return Response(
#                 {"error": "location is required as [longitude, latitude]."},
#                 status=status.HTTP_400_BAD_REQUEST
#             )


#         if target_id:
#             target_user = _get_user_by_id(target_id)
#             if not target_user:
#                 return Response(
#                     {"error": "User not found."},
#                     status=status.HTTP_404_NOT_FOUND
#                 )
#             linked_users = [target_user]
#         else:
#             linked_emails = list(set(getattr(request.user, 'linked_parents', []) + getattr(request.user, 'linked_dependents', [])))
#             if not linked_emails:
#                 return Response(
#                     {"error": "No users linked to your account. Please link a user first."},
#                     status=status.HTTP_400_BAD_REQUEST
#                 )
#             linked_users = list(User.objects(email__in=linked_emails))
#             if not linked_users:
#                 return Response(
#                     {"error": "Linked account not found in database."},
#                     status=status.HTTP_404_NOT_FOUND
#                 )


#         alert = Incident(
#             user_id=request.user,
#             location={'type': 'Point', 'coordinates': location},
#             status='active'
#         )
#         if target_id:
#             alert.parent_id = linked_users[0]
#         alert.save()

#         for user in linked_users:
#             send_push_notification(
#                 parent_id=str(user.id),
#                 title="SOS Emergency Alert!",
#                 body=f"{request.user.full_name or 'A linked user'} has triggered an emergency alert.",
#                 data={
#                     "alert_id": str(alert.id),
#                     "lat": str(location[1]),
#                     "lon": str(location[0])
#                 }
#             )

#         return Response({
#             "message": "Emergency alert triggered successfully.",
#             "alert_id": str(alert.id),
#             "notified_users": [str(u.id) for u in linked_users],
#         }, status=status.HTTP_201_CREATED)


# class EmergencyHistoryView(APIView):
#     """GET /api/emergency/history/ — fetch alert history for the authenticated user."""
#     permission_classes = [IsAuthenticated]

#     def get(self, request):
#         linked_emails = list(set(getattr(request.user, 'linked_dependents', []) + getattr(request.user, 'linked_parents', [])))
#         linked_users = User.objects(email__in=linked_emails)
        
#         all_users = list(linked_users) + [request.user]
        
#         incidents = Incident.objects(
#             user_id__in=all_users
#         ).order_by('-created_at')

#         data = []
#         for inc in incidents:
#             data.append({
#                 "id":         str(inc.id),
#                 "user_id":    str(inc.user_id.id) if getattr(inc, 'user_id', None) else None,
#                 "parent_id":  str(inc.parent_id.id) if getattr(inc, 'parent_id', None) else None,
#                 "location":   inc.location,
#                 "status":     inc.status,
#                 "created_at": inc.created_at.isoformat() if inc.created_at else None,
#                 "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
#             })

#         return Response(data, status=status.HTTP_200_OK)


# class ResolveIncidentView(APIView):
#     """POST /api/emergency/<incident_id>/resolve/ — mark an incident as resolved.

#     Only accessible by a parent who is the designated parent_id on the incident.
#     """
#     permission_classes = [IsAuthenticated]

#     def post(self, request, incident_id):
#         if getattr(request.user, 'role', '') != 'parent':
#             return Response(
#                 {"error": "Only parents can resolve incidents."},
#                 status=status.HTTP_403_FORBIDDEN
#             )

#         incident = Incident.objects(id=incident_id).first()
#         if not incident:
#             logger.warning(f"[RESOLVE] Incident {incident_id} not found")
#             return Response(
#                 {"error": "Incident not found."},
#                 status=status.HTTP_404_NOT_FOUND
#             )

#         incident_user_id = str(incident.user_id.id) if incident.user_id else None

#         if not is_admin and incident_user_id != user_id and not _users_are_linked(request.user, incident.user_id):
#             logger.warning(f"[RESOLVE] User {user_id} denied: not linked to incident owner")
#             return Response(
#                 {"error": "You are not authorised to resolve this incident."},
#                 status=status.HTTP_403_FORBIDDEN
#             )

#         if incident.status == 'resolved':
#             logger.info(f"[RESOLVE] Incident {incident_id} already resolved")
#             return Response(
#                 {"message": "Incident is already resolved."},
#                 status=status.HTTP_200_OK
#             )

#         from django.utils import timezone as tz
#         incident.status = 'resolved'
#         incident.resolved_by = request.user
#         incident.resolved_at = tz.now()
#         incident.save()

#         logger.info(f"[RESOLVE] Incident {incident_id} successfully resolved by {user_id}")
#         return Response({
#             "message": "Incident marked as resolved.",
#             "incident_id": str(incident.id),
#             "resolved_at": incident.resolved_at.isoformat()
#         }, status=status.HTTP_200_OK)


# class InitiateCallView(APIView):
#     """POST /api/emergency/initiate-call/ — initiate an Agora call and notify receiver."""
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         caller = request.user
#         receiver_id = request.data.get('receiver_id') or request.data.get('child_id')

#         if not receiver_id:
#             return Response({"error": "receiver_id or child_id is required."}, status=status.HTTP_400_BAD_REQUEST)

#         receiver = _get_user_by_id(receiver_id)
#         if not receiver:
#             return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)
#         if str(receiver.id) == str(caller.id):
#             return Response({"error": "You cannot call yourself."}, status=status.HTTP_400_BAD_REQUEST)
#         if not _users_are_linked(caller, receiver):
#             return Response(
#                 {"error": "You are not authorised to call this user."},
#                 status=status.HTTP_403_FORBIDDEN
#             )

#         agora_app_id = (settings.AGORA_APP_ID or '').strip()
#         if not agora_app_id:
#             return Response({"error": "Agora App ID is not configured on the server."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#         logger.warning(f"[CALL] Using AGORA_APP_ID='{agora_app_id}' (len={len(agora_app_id)})")

#         caller_uid = _get_agora_uid(str(caller.id))
#         receiver_uid = _get_agora_uid(str(receiver.id))
#         short_salt = uuid.uuid4().hex[:6]
#         channel_name = f"call_{short_salt}"

#         try:
#             token = generate_agora_token(channel_name, uid=0)
#         except ValueError as e:
#             return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#         call = CallRecord(
#             caller=caller,
#             receiver=receiver,
#             channel_name=channel_name,
#             status='initiated',
#         )
#         call.save()

#         receiver_fcm_token = getattr(receiver, 'fcm_token', None)

#         if not receiver_fcm_token:
#             call.status = 'initiated'
#             call.notification_error = 'Receiver has no FCM token saved.'
#             call.save()
#             logger.warning(f"[CALL] User {receiver.id} has no FCM token saved.")
#         else:
#             try:
#                 expo_data = {
#                     'type': 'incoming_call',
#                     'call_id': str(call.id),
#                     'channel_name': str(channel_name),
#                     'token': str(token),
#                     'agora_app_id': agora_app_id,
#                     'uid': str(receiver_uid),
#                     'caller_id': str(caller.id),
#                     'caller_name': str(caller.full_name or caller.email)
#                 }
#                 success = send_expo_push(
#                     receiver_fcm_token,
#                     data=expo_data,
#                     title='Incoming Call',
#                     body=f'{caller.full_name or caller.email} is calling',
#                 )
#                 if success:
#                     call.status = 'ringing'
#                     call.notification_sent = True
#                     call.save()
#                     logger.info(f"[CALL] Expo push sent successfully to {receiver.id}")
#                 else:
#                     call.status = 'initiated'
#                     call.notification_error = 'Expo push send failed'
#                     call.save()
#                     logger.warning(f"[CALL] Expo push failed for {receiver.id}")
#             except Exception as e:
#                 call.status = 'initiated'
#                 call.notification_error = str(e)
#                 call.save()
#                 logger.error(f"[CALL] Error sending Expo notification: {e}")

#         response_data = {
#             "message": "Call initiated",
#             "call_id": str(call.id),
#             "channel_name": channel_name,
#             "token": token,
#             "agora_app_id": agora_app_id,
#             "uid": caller_uid,
#             "call": _serialize_call(call),
#         }
#         logger.info(f"[CALL] initiate-call response: channel_name='{channel_name}' uid={caller_uid} token_prefix={token[:20]}... app_id='{agora_app_id}'")
#         return Response(response_data, status=status.HTTP_201_CREATED)


# class AnswerCallView(APIView):
#     permission_classes = [IsAuthenticated]

#     def post(self, request, call_id):
#         call = _get_call_by_id(call_id)
#         if not call:
#             return Response({"error": "Call not found."}, status=status.HTTP_404_NOT_FOUND)
#         if not _ensure_call_participant(call, request.user):
#             return Response({"error": "You are not authorised to update this call."}, status=status.HTTP_403_FORBIDDEN)
#         if str(call.receiver.id) != str(request.user.id):
#             return Response({"error": "Only the receiver can answer this call."}, status=status.HTTP_403_FORBIDDEN)
#         if call.status in ('ended', 'missed', 'failed'):
#             return Response({"error": f"Cannot answer a call with status '{call.status}'."}, status=status.HTTP_400_BAD_REQUEST)

#         from django.utils import timezone as tz
#         if call.status != 'answered':
#             call.status = 'answered'
#             call.answered_at = tz.now()
#             call.save()

#             caller_fcm = getattr(call.caller, 'fcm_token', None)
#             if caller_fcm:
#                 try:
#                     caller_uid = _get_agora_uid(str(call.caller.id))
#                     expo_data = {
#                         'type': 'call_answered',
#                         'call_id': str(call.id),
#                         'channel_name': str(call.channel_name),
#                         'agora_app_id': settings.AGORA_APP_ID,
#                         'uid': str(caller_uid),
#                     }
#                     send_expo_push(caller_fcm, data=expo_data)
#                     logger.info(f"[CALL] Answer notification sent to caller {call.caller.id}")
#                 except Exception as e:
#                     logger.error(f"[CALL] Error notifying caller of answer: {e}")

#         return Response({
#             "message": "Call answered.",
#             "call": _serialize_call(call),
#         }, status=status.HTTP_200_OK)


# class EndCallView(APIView):
#     permission_classes = [IsAuthenticated]

#     def post(self, request, call_id):
#         call = _get_call_by_id(call_id)
#         if not call:
#             return Response({"error": "Call not found."}, status=status.HTTP_404_NOT_FOUND)
#         if not _ensure_call_participant(call, request.user):
#             return Response({"error": "You are not authorised to update this call."}, status=status.HTTP_403_FORBIDDEN)
#         if call.status in ('ended', 'missed', 'failed'):
#             return Response({
#                 "message": "Call is already closed.",
#                 "call": _serialize_call(call),
#             }, status=status.HTTP_200_OK)

#         from django.utils import timezone as tz
#         ended_at = tz.now()
#         call.ended_at = ended_at
#         call.end_reason = request.data.get('reason') or 'ended_by_participant'

#         if call.answered_at:
#             call.status = 'ended'
#             ended = ended_at.replace(tzinfo=None)
#             answered = call.answered_at.replace(tzinfo=None)
#             call.duration_seconds = max(0, int((ended - answered).total_seconds()))
#         else:
#             call.status = 'missed'
#             call.duration_seconds = 0

#         call.save()

#         # Notify the other party about the missed/ended call
#         other_party = call.receiver if request.user.id == call.caller.id else call.caller
#         other_token = getattr(other_party, 'fcm_token', None)
#         if other_token and call.status == 'missed':
#             try:
#                 send_expo_push(
#                     other_token,
#                     data={
#                         'type': 'call_missed',
#                         'call_id': str(call.id),
#                         'reason': call.end_reason or 'missed',
#                     },
#                     title='Missed Call',
#                     body=f'{call.caller.full_name if call.caller else "Someone"} called',
#                 )
#             except Exception as e:
#                 logger.error(f"[CALL] Error notifying other party of missed call: {e}")

#         return Response({
#             "message": "Call ended.",
#             "call": _serialize_call(call),
#         }, status=status.HTTP_200_OK)


# class CallHistoryView(APIView):
#     permission_classes = [IsAuthenticated]

#     def get(self, request):
#         try:
#             limit = min(int(request.query_params.get('limit', 50)), 100)
#         except (TypeError, ValueError):
#             limit = 50

#         calls = CallRecord.objects(
#             Q(caller=request.user) | Q(receiver=request.user)
#         ).order_by('-started_at')[:limit]

#         return Response([_serialize_call(call) for call in calls], status=status.HTTP_200_OK)
# # from rest_framework.views import APIView
# # from rest_framework.response import Response
# # from rest_framework import status
# # from rest_framework.permissions import IsAuthenticated
# # import logging
# # from emergency.models import Incident
# # from users.models import User
# # from shared.utils import send_push_notification, generate_agora_token
# # from firebase_admin import messaging

# # logger = logging.getLogger(__name__)


# # class EmergencyAlertView(APIView):
# #     """POST /api/emergency/ — trigger an SOS alert automatically via location."""
# #     permission_classes = [IsAuthenticated]

# #     def post(self, request):
# #         data = request.data
# #         parent_id = data.get('parent_id')   # optional — auto-resolved if omitted
# #         location = data.get('location')     # [longitude, latitude]

# #         if not location or not isinstance(location, list) or len(location) != 2:
# #             return Response(
# #                 {"error": "location is required as [longitude, latitude]."},
# #                 status=status.HTTP_400_BAD_REQUEST
# #             )

# #         # ── Resolve parent ────────────────────────────────────────────
# #         if parent_id:
# #             parent = User.objects(id=parent_id).first()
# #             if not parent:
# #                 return Response(
# #                     {"error": "Parent user not found."},
# #                     status=status.HTTP_404_NOT_FOUND
# #                 )
# #         else:
# #             # Auto-find from the child's linked_parents list
# #             parent_emails = getattr(request.user, 'linked_parents', [])
# #             if not parent_emails:
# #                 return Response(
# #                     {"error": "No parents linked to your account. Ask your parent to link you first."},
# #                     status=status.HTTP_400_BAD_REQUEST
# #                 )
# #             parent = User.objects(email__in=parent_emails).first()
# #             if not parent:
# #                 return Response(
# #                     {"error": "Linked parent account not found in database."},
# #                     status=status.HTTP_404_NOT_FOUND
# #                 )
# #         # ─────────────────────────────────────────────────────────────

# #         alert = Incident(
# #             user_id=request.user,
# #             parent_id=parent,
# #             location={'type': 'Point', 'coordinates': location},
# #             status='active'
# #         )
# #         alert.save()

# #         send_push_notification(
# #             parent_id=str(parent.id),
# #             title="SOS Emergency Alert!",
# #             body=f"{request.user.full_name or 'Your dependent'} has triggered an emergency alert.",
# #             data={
# #                 "alert_id": str(alert.id),
# #                 "lat": str(location[1]),
# #                 "lon": str(location[0])
# #             }
# #         )

# #         return Response({
# #             "message": "Emergency alert triggered successfully.",
# #             "alert_id": str(alert.id),
# #             "parent_id": str(parent.id),
# #         }, status=status.HTTP_201_CREATED)



# # class EmergencyHistoryView(APIView):
# #     """GET /api/emergency/history/ — fetch alert history for the authenticated user.

# #     - Parents  → all alerts where user_id is one of their linked_dependents.
# #     - Children / others → their own alerts only.
# #     """
# #     permission_classes = [IsAuthenticated]

# #     def get(self, request):
# #         user_role = getattr(request.user, 'role', '')

# #         if user_role == 'parent':
# #             # linked_dependents stores emails — resolve them to User objects first
# #             dependent_emails = getattr(request.user, 'linked_dependents', [])
# #             child_users = User.objects(email__in=dependent_emails)
# #             incidents = Incident.objects(
# #                 user_id__in=list(child_users)
# #             ).order_by('-created_at')
# #         else:
# #             incidents = Incident.objects(
# #                 user_id=request.user
# #             ).order_by('-created_at')

# #         data = []
# #         for inc in incidents:
# #             data.append({
# #                 "id":         str(inc.id),
# #                 "user_id":    str(inc.user_id.id) if inc.user_id else None,
# #                 "parent_id":  str(inc.parent_id.id) if inc.parent_id else None,
# #                 "location":   inc.location,
# #                 "status":     inc.status,
# #                 "created_at": inc.created_at.isoformat() if inc.created_at else None,
# #                 "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
# #             })

# #         return Response(data, status=status.HTTP_200_OK)


# # class ResolveIncidentView(APIView):
# #     """POST /api/emergency/<incident_id>/resolve/ — mark an incident as resolved.

# #     Only accessible by a parent who is the designated parent_id on the incident.
# #     """
# #     permission_classes = [IsAuthenticated]

# #     def post(self, request, incident_id):
# #         user_role = getattr(request.user, 'role', '')
# #         is_admin = getattr(request.user, 'is_staff', False) or getattr(request.user, 'is_superuser', False)
# #         user_id = str(request.user.id)

# #         logger.info(f"[RESOLVE] User {user_id} (role={user_role}, admin={is_admin}) attempting to resolve incident {incident_id}")

# #         # Only parents and admins can resolve incidents
# #         if user_role != 'parent' and not is_admin:
# #             logger.warning(f"[RESOLVE] User {user_id} denied: not parent or admin (role={user_role})")
# #             return Response(
# #                 {"error": "Only parents and admins can resolve incidents."},
# #                 status=status.HTTP_403_FORBIDDEN
# #             )

# #         incident = Incident.objects(id=incident_id).first()
# #         if not incident:
# #             logger.warning(f"[RESOLVE] Incident {incident_id} not found")
# #             return Response(
# #                 {"error": "Incident not found."},
# #                 status=status.HTTP_404_NOT_FOUND
# #             )

# #         incident_parent_id = str(incident.parent_id.id) if incident.parent_id else None
# #         logger.info(f"[RESOLVE] Incident parent_id: {incident_parent_id}, requesting user: {user_id}")

# #         # Parents can only resolve their own incidents; admins can resolve any
# #         if user_role == 'parent' and incident_parent_id != user_id:
# #             logger.warning(f"[RESOLVE] Parent {user_id} denied: not owner of incident (owner={incident_parent_id})")
# #             return Response(
# #                 {"error": "You are not authorised to resolve this incident."},
# #                 status=status.HTTP_403_FORBIDDEN
# #             )

# #         if incident.status == 'resolved':
# #             logger.info(f"[RESOLVE] Incident {incident_id} already resolved")
# #             return Response(
# #                 {"message": "Incident is already resolved."},
# #                 status=status.HTTP_200_OK
# #             )

# #         from django.utils import timezone as tz
# #         incident.status = 'resolved'
# #         incident.resolved_by = request.user
# #         incident.resolved_at = tz.now()
# #         incident.save()

# #         logger.info(f"[RESOLVE] Incident {incident_id} successfully resolved by {user_id}")
# #         return Response({
# #             "message": "Incident marked as resolved.",
# #             "incident_id": str(incident.id),
# #             "resolved_at": incident.resolved_at.isoformat()
# #         }, status=status.HTTP_200_OK)


# # class InitiateCallView(APIView):
# #     """POST /api/emergency/initiate-call/ — initiate an Agora call and notify receiver."""
# #     permission_classes = [IsAuthenticated]

# #     def post(self, request):
# #         caller = request.user
# #         receiver_id = request.data.get('child_id') # الأي دي بتاع الطرف التاني (الابن)

# #         if not receiver_id:
# #             return Response({"error": "child_id is required."}, status=status.HTTP_400_BAD_REQUEST)

# #         # 1. البحث عن المستخدم بالطريقة المتوافقة مع باقي الملف
# #         receiver = User.objects(id=receiver_id).first()
# #         if not receiver:
# #             return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)

# #         # 2. تكوين اسم غرفة مميز للمكالمة دي
# #         channel_name = f"family_call_{caller.id}_{receiver.id}"

# #         # 3. توليد التوكن بتاع Agora
# #         token = generate_agora_token(channel_name)

# #         # 4. إرسال الإشعار لموبايل الطرف التاني (لو عنده FCM Token)
# #         receiver_fcm_token = getattr(receiver, 'fcm_token', None)

# #         if receiver_fcm_token:
# #             try:
# #                 # بنبعت الـ Data كـ Strings عشان الموبايل يفهمها
# #                 message = messaging.Message(
# #                     data={
# #                         'type': 'incoming_call',
# #                         'channel_name': str(channel_name),
# #                         'token': str(token),
# #                         'caller_name': str(caller.full_name or caller.email)
# #                     },
# #                     token=receiver_fcm_token,
# #                 )
# #                 response = messaging.send(message)
# #                 logger.info(f"[CALL] Notification sent successfully: {response}")
# #             except Exception as e:
# #                 logger.error(f"[CALL] Error sending Firebase notification: {e}")
# #         else:
# #             logger.warning(f"[CALL] User {receiver.id} has no FCM token saved.")

# #         # 5. بنرد على الأب بالبيانات عشان يفتح المكالمة من عنده
# #         return Response({
# #             "message": "Call initiated",
# #             "channel_name": channel_name,
# #             "token": token
# #         }, status=status.HTTP_200_OK)

# # from rest_framework.views import APIView
# # from rest_framework.response import Response
# # from rest_framework import status
# # from rest_framework.permissions import IsAuthenticated

# # from emergency.models import Incident
# # from shared.utils import send_push_notification


# # class EmergencyAlertView(APIView):
# #     permission_classes = [IsAuthenticated]

# #     def post(self, request):
# #         """POST /api/emergency/ — trigger a manual SOS alert"""
# #         data = request.data
# #         parent_id = data.get('parent_id')
# #         message = data.get('message', 'Emergency Alert triggered!')
# #         location = data.get('location')  # must be [longitude, latitude]

# #         if  not location:
# #             return Response(
# #                 {"error": "parent_id and location [lon, lat] are required."},
# #                 status=status.HTTP_400_BAD_REQUEST
# #             )
# #         alert.save()

# #         send_push_notification(
# #             parent_id=parent_id,
# #             title="Emergency Alert!",
# #             body=message,
# #             data={
# #                 "alert_id": str(alert.id),
# #                 "lat": str(location[1]),
# #                 "lon": str(location[0])
# #             }
# #         )

# #         return Response({
# #             "message": "Emergency alert triggered successfully.",
# #             "alert_id": str(alert.id)
# #         }, status=status.HTTP_201_CREATED)


# # class EmergencyHistoryView(APIView):
# #     permission_classes = [IsAuthenticated]

# #     def get(self, request):
# #         if request.user.role == 'parent':
# #             child_ids = [dep.id for dep in request.user.linked_dependents]
# #             incidents = Incident.objects(
# #                 user_id__in=child_ids).order_by('-created_at')
# #         else:
# #             incidents = Incident.objects(
# #                 user_id=request.user).order_by('-created_at')

# #         incidents_data = [
# #             {
# #                 "id":        str(inc.id),
# #                 "type":      inc.type,
# #                 "message":   inc.ai_perception,
# #                 "location":  inc.location,
# #                 "created_at": inc.created_at.isoformat(),
# #                 "status":    inc.status,
# #                 "user_id":   str(inc.user_id.id) if inc.user_id else None
# #             }
# #             for inc in incidents
# #         ]

# #         return Response(incidents_data, status=status.HTTP_200_OK)


# class NotificationsView(APIView):
#     """
#     GET /api/emergency/notifications/ — combined feed of recent calls + incidents
#     for the authenticated user (Facebook-style bell feed).
#     Auto-resolves notifications older than 24 hours; excludes seen ones from count.
#     """
#     permission_classes = [IsAuthenticated]

#     def get(self, request):
#         limit = 20
#         from django.utils import timezone as tz
#         from datetime import timedelta
#         cutoff = tz.now() - timedelta(hours=24)

#         seen_set = set(getattr(request.user, 'seen_notifications', []) or [])
#         results = []

#         # 1. Recent calls involving the user (within 24h)
#         calls = CallRecord.objects(
#             Q(caller=request.user) | Q(receiver=request.user),
#             started_at__gte=cutoff,
#         ).order_by('-started_at')[:limit]

#         for call in calls:
#             is_missed = call.status in ('missed', 'initiated', 'ringing')
#             other = call.caller if call.receiver == request.user else call.receiver
#             cid = str(call.id)
#             results.append({
#                 'id': cid,
#                 'type': 'missed_call' if is_missed else 'call',
#                 'other_user_id': str(other.id) if other else None,
#                 'other_user_name': other.full_name if other else 'Unknown',
#                 'other_user_email': other.email if other else '',
#                 'message': f"{'Missed call' if is_missed else 'Call'} from {other.full_name if other else 'Unknown'}",
#                 'timestamp': call.started_at.isoformat() if call.started_at else None,
#                 'status': call.status,
#                 'seen': cid in seen_set,
#             })

#         # 2. Active incidents involving the user or their dependents (within 24h)
#         caregiver_rels = UserRelationship.objects(caregiver_id=request.user)
#         caregiver_dependent_ids = [str(rel.dependent_id.id) for rel in caregiver_rels]
#         involved_ids = [str(request.user.id)] + caregiver_dependent_ids
#         involved_users = User.objects(id__in=involved_ids)

#         incidents = Incident.objects(
#             user_id__in=involved_users,
#             created_at__gte=cutoff,
#         ).order_by('-created_at')[:limit]

#         for inc in incidents:
#             subject = inc.user_id
#             iid = str(inc.id)
#             results.append({
#                 'id': iid,
#                 'type': 'alert',
#                 'other_user_id': str(subject.id) if subject else None,
#                 'other_user_name': subject.full_name if subject else 'Unknown',
#                 'other_user_email': subject.email if subject else '',
#                 'message': f"{'Active' if inc.status == 'active' else 'Resolved'} alert for {subject.full_name if subject else 'a user'}",
#                 'timestamp': inc.created_at.isoformat() if inc.created_at else None,
#                 'status': inc.status,
#                 'seen': iid in seen_set,
#             })

#         # Sort combined feed by timestamp descending
#         results.sort(key=lambda r: r['timestamp'] or '', reverse=True)

#         return Response({
#             'notifications': results[:limit],
#             'unseen_count': sum(1 for r in results if not r['seen']),
#         }, status=status.HTTP_200_OK)


# class MarkNotificationsSeenView(APIView):
#     """
#     POST /api/emergency/notifications/mark-seen/ — mark notifications as seen.
#     Body: { "ids": ["id1", "id2", ...] }
#     """
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         ids = request.data.get('ids', [])
#         if not isinstance(ids, list) or not ids:
#             return Response({'error': 'ids must be a non-empty list.'}, status=status.HTTP_400_BAD_REQUEST)

#         seen = set(getattr(request.user, 'seen_notifications', []) or [])
#         for nid in ids:
#             seen.add(str(nid))

#         request.user.seen_notifications = list(seen)
#         request.user.save()
#         return Response({'message': f'{len(ids)} notifications marked as seen.'}, status=status.HTTP_200_OK)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
import logging
import uuid
from mongoengine import Q
from mongoengine.errors import ValidationError
from django.conf import settings

from emergency.models import CallRecord, Incident
from users.models import User, UserRelationship
from shared.utils import send_expo_push, send_push_notification, generate_agora_token

logger = logging.getLogger(__name__)


def _get_agora_uid(user_id_str):
    return int(user_id_str[:8], 16) % 100000


def _get_user_by_id(user_id):
    try:
        return User.objects(id=user_id).first()
    except (ValidationError, TypeError):
        return None


def _get_call_by_id(call_id):
    try:
        return CallRecord.objects(id=call_id).first()
    except (ValidationError, TypeError):
        return None


def _users_are_linked(caller, receiver):
    if getattr(caller, 'role', '') == 'admin':
        return True

    caller_email = getattr(caller, 'email', None)
    receiver_email = getattr(receiver, 'email', None)
    if receiver_email in getattr(caller, 'linked_dependents', []):
        return True
    if receiver_email in getattr(caller, 'linked_parents', []):
        return True
    if caller_email in getattr(receiver, 'linked_dependents', []):
        return True
    if caller_email in getattr(receiver, 'linked_parents', []):
        return True

    return UserRelationship.objects(
        Q(caregiver_id=caller, dependent_id=receiver) |
        Q(caregiver_id=receiver, dependent_id=caller)
    ).first() is not None


def _serialize_call(call):
    return {
        "id": str(call.id),
        "caller": {
            "id": str(call.caller.id),
            "full_name": call.caller.full_name,
            "email": call.caller.email,
            "avatar": call.caller.avatar,
        } if call.caller else None,
        "receiver": {
            "id": str(call.receiver.id),
            "full_name": call.receiver.full_name,
            "email": call.receiver.email,
            "avatar": call.receiver.avatar,
        } if call.receiver else None,
        "channel_name": call.channel_name,
        "status": call.status,
        "started_at": call.started_at.isoformat() if call.started_at else None,
        "answered_at": call.answered_at.isoformat() if call.answered_at else None,
        "ended_at": call.ended_at.isoformat() if call.ended_at else None,
        "duration_seconds": call.duration_seconds or 0,
        "end_reason": call.end_reason,
        "notification_sent": call.notification_sent,
        "notification_error": call.notification_error,
    }


def _ensure_call_participant(call, user):
    user_id = str(user.id)
    return str(call.caller.id) == user_id or str(call.receiver.id) == user_id


class EmergencyAlertView(APIView):
    """POST /api/emergency/ — trigger an SOS alert automatically via location."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data
        target_id = data.get('parent_id') or data.get('target_id')
        location = data.get('location')

        if not location or not isinstance(location, list) or len(location) != 2:
            return Response(
                {"error": "location is required as [longitude, latitude]."},
                status=status.HTTP_400_BAD_REQUEST
            )


        if target_id:
            target_user = _get_user_by_id(target_id)
            if not target_user:
                return Response(
                    {"error": "User not found."},
                    status=status.HTTP_404_NOT_FOUND
                )
            linked_users = [target_user]
        else:
            linked_emails = list(set(getattr(request.user, 'linked_parents', []) + getattr(request.user, 'linked_dependents', [])))
            if not linked_emails:
                return Response(
                    {"error": "No users linked to your account. Please link a user first."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            linked_users = list(User.objects(email__in=linked_emails))
            if not linked_users:
                return Response(
                    {"error": "Linked account not found in database."},
                    status=status.HTTP_404_NOT_FOUND
                )


        alert = Incident(
            user_id=request.user,
            location={'type': 'Point', 'coordinates': location},
            status='active'
        )
        if target_id:
            alert.parent_id = linked_users[0]
        alert.save()

        for user in linked_users:
            send_push_notification(
                parent_id=str(user.id),
                title="SOS Emergency Alert!",
                body=f"{request.user.full_name or 'A linked user'} has triggered an emergency alert.",
                data={
                    "alert_id": str(alert.id),
                    "lat": str(location[1]),
                    "lon": str(location[0])
                }
            )

        return Response({
            "message": "Emergency alert triggered successfully.",
            "alert_id": str(alert.id),
            "notified_users": [str(u.id) for u in linked_users],
        }, status=status.HTTP_201_CREATED)


class EmergencyHistoryView(APIView):
    """GET /api/emergency/history/ — fetch alert history for the authenticated user."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        linked_emails = list(set(getattr(request.user, 'linked_dependents', []) + getattr(request.user, 'linked_parents', [])))
        linked_users = User.objects(email__in=linked_emails)
        
        all_users = list(linked_users) + [request.user]
        
        incidents = Incident.objects(
            user_id__in=all_users
        ).order_by('-created_at')

        data = []
        for inc in incidents:
            data.append({
                "id":         str(inc.id),
                "user_id":    str(inc.user_id.id) if getattr(inc, 'user_id', None) else None,
                "parent_id":  str(inc.parent_id.id) if getattr(inc, 'parent_id', None) else None,
                "location":   inc.location,
                "status":     inc.status,
                "created_at": inc.created_at.isoformat() if inc.created_at else None,
                "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
            })

        return Response(data, status=status.HTTP_200_OK)


class ResolveIncidentView(APIView):
    """POST /api/emergency/<incident_id>/resolve/ — mark an incident as resolved."""
    permission_classes = [IsAuthenticated]

    def post(self, request, incident_id):
        is_admin = getattr(request.user, 'is_staff', False) or getattr(request.user, 'is_superuser', False) or getattr(request.user, 'role', '') == 'admin'
        user_id = str(request.user.id)

        try:
            incident = Incident.objects(id=incident_id).first()
        except (ValidationError, TypeError):
            incident = None
        if not incident:
            logger.warning(f"[RESOLVE] Incident {incident_id} not found")
            return Response(
                {"error": "Incident not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        incident_user_id = str(incident.user_id.id) if incident.user_id else None

        if not is_admin and incident_user_id != user_id and not _users_are_linked(request.user, incident.user_id):
            logger.warning(f"[RESOLVE] User {user_id} denied: not linked to incident owner")
            return Response(
                {"error": "You are not authorised to resolve this incident."},
                status=status.HTTP_403_FORBIDDEN
            )

        if incident.status == 'resolved':
            logger.info(f"[RESOLVE] Incident {incident_id} already resolved")
            return Response(
                {"message": "Incident is already resolved."},
                status=status.HTTP_200_OK
            )

        from django.utils import timezone as tz
        incident.status = 'resolved'
        incident.resolved_by = request.user
        incident.resolved_at = tz.now()
        incident.save()

        logger.info(f"[RESOLVE] Incident {incident_id} successfully resolved by {user_id}")
        return Response({
            "message": "Incident marked as resolved.",
            "incident_id": str(incident.id),
            "resolved_at": incident.resolved_at.isoformat()
        }, status=status.HTTP_200_OK)


class InitiateCallView(APIView):
    """POST /api/emergency/initiate-call/ — initiate an Agora call and notify receiver."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        caller = request.user
        receiver_id = request.data.get('receiver_id') or request.data.get('child_id')

        if not receiver_id:
            return Response({"error": "receiver_id or child_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        receiver = _get_user_by_id(receiver_id)
        if not receiver:
            return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)
        if str(receiver.id) == str(caller.id):
            return Response({"error": "You cannot call yourself."}, status=status.HTTP_400_BAD_REQUEST)
        if not _users_are_linked(caller, receiver):
            return Response(
                {"error": "You are not authorised to call this user."},
                status=status.HTTP_403_FORBIDDEN
            )

        agora_app_id = (settings.AGORA_APP_ID or '').strip()
        if not agora_app_id:
            return Response({"error": "Agora App ID is not configured on the server."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        logger.warning(f"[CALL] Using AGORA_APP_ID='{agora_app_id}' (len={len(agora_app_id)})")

        caller_uid = _get_agora_uid(str(caller.id))
        receiver_uid = _get_agora_uid(str(receiver.id))
        short_salt = uuid.uuid4().hex[:6]
        channel_name = f"call_{short_salt}"

        try:
            token = generate_agora_token(channel_name, uid=0)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        call = CallRecord(
            caller=caller,
            receiver=receiver,
            channel_name=channel_name,
            status='initiated',
        )
        call.save()

        receiver_fcm_token = getattr(receiver, 'fcm_token', None)

        if not receiver_fcm_token:
            call.status = 'initiated'
            call.notification_error = 'Receiver has no FCM token saved.'
            call.save()
            logger.warning(f"[CALL] User {receiver.id} has no FCM token saved.")
        else:
            try:
                expo_data = {
                    'type': 'incoming_call',
                    'call_id': str(call.id),
                    'channel_name': str(channel_name),
                    'token': str(token),
                    'agora_app_id': agora_app_id,
                    'uid': str(receiver_uid),
                    'caller_id': str(caller.id),
                    'caller_name': str(caller.full_name or caller.email)
                }
                success = send_expo_push(
                    receiver_fcm_token,
                    data=expo_data,
                    title='Incoming Call',
                    body=f'{caller.full_name or caller.email} is calling',
                )
                if success:
                    call.status = 'ringing'
                    call.notification_sent = True
                    call.save()
                    logger.info(f"[CALL] Expo push sent successfully to {receiver.id}")
                else:
                    call.status = 'initiated'
                    call.notification_error = 'Expo push send failed'
                    call.save()
                    logger.warning(f"[CALL] Expo push failed for {receiver.id}")
            except Exception as e:
                call.status = 'initiated'
                call.notification_error = str(e)
                call.save()
                logger.error(f"[CALL] Error sending Expo notification: {e}")

        response_data = {
            "message": "Call initiated",
            "call_id": str(call.id),
            "channel_name": channel_name,
            "token": token,
            "agora_app_id": agora_app_id,
            "uid": caller_uid,
            "call": _serialize_call(call),
        }
        logger.info(f"[CALL] initiate-call response: channel_name='{channel_name}' uid={caller_uid} token_prefix={token[:20]}... app_id='{agora_app_id}'")
        return Response(response_data, status=status.HTTP_201_CREATED)


class AnswerCallView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, call_id):
        call = _get_call_by_id(call_id)
        if not call:
            return Response({"error": "Call not found."}, status=status.HTTP_404_NOT_FOUND)
        if not _ensure_call_participant(call, request.user):
            return Response({"error": "You are not authorised to update this call."}, status=status.HTTP_403_FORBIDDEN)
        if str(call.receiver.id) != str(request.user.id):
            return Response({"error": "Only the receiver can answer this call."}, status=status.HTTP_403_FORBIDDEN)
        if call.status in ('ended', 'missed', 'failed'):
            return Response({"error": f"Cannot answer a call with status '{call.status}'."}, status=status.HTTP_400_BAD_REQUEST)

        from django.utils import timezone as tz
        if call.status != 'answered':
            call.status = 'answered'
            call.answered_at = tz.now()
            call.save()

            caller_fcm = getattr(call.caller, 'fcm_token', None)
            if caller_fcm:
                try:
                    caller_uid = _get_agora_uid(str(call.caller.id))
                    expo_data = {
                        'type': 'call_answered',
                        'call_id': str(call.id),
                        'channel_name': str(call.channel_name),
                        'agora_app_id': settings.AGORA_APP_ID,
                        'uid': str(caller_uid),
                    }
                    send_expo_push(caller_fcm, data=expo_data)
                    logger.info(f"[CALL] Answer notification sent to caller {call.caller.id}")
                except Exception as e:
                    logger.error(f"[CALL] Error notifying caller of answer: {e}")

        return Response({
            "message": "Call answered.",
            "call": _serialize_call(call),
        }, status=status.HTTP_200_OK)


class EndCallView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, call_id):
        call = _get_call_by_id(call_id)
        if not call:
            return Response({"error": "Call not found."}, status=status.HTTP_404_NOT_FOUND)
        if not _ensure_call_participant(call, request.user):
            return Response({"error": "You are not authorised to update this call."}, status=status.HTTP_403_FORBIDDEN)
        if call.status in ('ended', 'missed', 'failed'):
            return Response({
                "message": "Call is already closed.",
                "call": _serialize_call(call),
            }, status=status.HTTP_200_OK)

        from django.utils import timezone as tz
        ended_at = tz.now()
        call.ended_at = ended_at
        call.end_reason = request.data.get('reason') or 'ended_by_participant'

        if call.answered_at:
            call.status = 'ended'
            ended = ended_at.replace(tzinfo=None)
            answered = call.answered_at.replace(tzinfo=None)
            call.duration_seconds = max(0, int((ended - answered).total_seconds()))
        else:
            call.status = 'missed'
            call.duration_seconds = 0

        call.save()

        # Notify the other party about the missed/ended call
        other_party = call.receiver if request.user.id == call.caller.id else call.caller
        other_token = getattr(other_party, 'fcm_token', None)
        if other_token and call.status == 'missed':
            try:
                send_expo_push(
                    other_token,
                    data={
                        'type': 'call_missed',
                        'call_id': str(call.id),
                        'reason': call.end_reason or 'missed',
                    },
                    title='Missed Call',
                    body=f'{call.caller.full_name if call.caller else "Someone"} called',
                )
            except Exception as e:
                logger.error(f"[CALL] Error notifying other party of missed call: {e}")

        return Response({
            "message": "Call ended.",
            "call": _serialize_call(call),
        }, status=status.HTTP_200_OK)


class CallHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            limit = min(int(request.query_params.get('limit', 50)), 100)
        except (TypeError, ValueError):
            limit = 50

        calls = CallRecord.objects(
            Q(caller=request.user) | Q(receiver=request.user)
        ).order_by('-started_at')[:limit]

        return Response([_serialize_call(call) for call in calls], status=status.HTTP_200_OK)
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from rest_framework.permissions import IsAuthenticated
# import logging
# from emergency.models import Incident
# from users.models import User
# from shared.utils import send_push_notification, generate_agora_token
# from firebase_admin import messaging

# logger = logging.getLogger(__name__)


# class EmergencyAlertView(APIView):
#     """POST /api/emergency/ — trigger an SOS alert automatically via location."""
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         data = request.data
#         parent_id = data.get('parent_id')   # optional — auto-resolved if omitted
#         location = data.get('location')     # [longitude, latitude]

#         if not location or not isinstance(location, list) or len(location) != 2:
#             return Response(
#                 {"error": "location is required as [longitude, latitude]."},
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         # ── Resolve parent ────────────────────────────────────────────
#         if parent_id:
#             parent = User.objects(id=parent_id).first()
#             if not parent:
#                 return Response(
#                     {"error": "Parent user not found."},
#                     status=status.HTTP_404_NOT_FOUND
#                 )
#         else:
#             # Auto-find from the child's linked_parents list
#             parent_emails = getattr(request.user, 'linked_parents', [])
#             if not parent_emails:
#                 return Response(
#                     {"error": "No parents linked to your account. Ask your parent to link you first."},
#                     status=status.HTTP_400_BAD_REQUEST
#                 )
#             parent = User.objects(email__in=parent_emails).first()
#             if not parent:
#                 return Response(
#                     {"error": "Linked parent account not found in database."},
#                     status=status.HTTP_404_NOT_FOUND
#                 )
#         # ─────────────────────────────────────────────────────────────

#         alert = Incident(
#             user_id=request.user,
#             parent_id=parent,
#             location={'type': 'Point', 'coordinates': location},
#             status='active'
#         )
#         alert.save()

#         send_push_notification(
#             parent_id=str(parent.id),
#             title="SOS Emergency Alert!",
#             body=f"{request.user.full_name or 'Your dependent'} has triggered an emergency alert.",
#             data={
#                 "alert_id": str(alert.id),
#                 "lat": str(location[1]),
#                 "lon": str(location[0])
#             }
#         )

#         return Response({
#             "message": "Emergency alert triggered successfully.",
#             "alert_id": str(alert.id),
#             "parent_id": str(parent.id),
#         }, status=status.HTTP_201_CREATED)



# class EmergencyHistoryView(APIView):
#     """GET /api/emergency/history/ — fetch alert history for the authenticated user.

#     - Parents  → all alerts where user_id is one of their linked_dependents.
#     - Children / others → their own alerts only.
#     """
#     permission_classes = [IsAuthenticated]

#     def get(self, request):
#         user_role = getattr(request.user, 'role', '')

#         if user_role == 'parent':
#             # linked_dependents stores emails — resolve them to User objects first
#             dependent_emails = getattr(request.user, 'linked_dependents', [])
#             child_users = User.objects(email__in=dependent_emails)
#             incidents = Incident.objects(
#                 user_id__in=list(child_users)
#             ).order_by('-created_at')
#         else:
#             incidents = Incident.objects(
#                 user_id=request.user
#             ).order_by('-created_at')

#         data = []
#         for inc in incidents:
#             data.append({
#                 "id":         str(inc.id),
#                 "user_id":    str(inc.user_id.id) if inc.user_id else None,
#                 "parent_id":  str(inc.parent_id.id) if inc.parent_id else None,
#                 "location":   inc.location,
#                 "status":     inc.status,
#                 "created_at": inc.created_at.isoformat() if inc.created_at else None,
#                 "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
#             })

#         return Response(data, status=status.HTTP_200_OK)


# class ResolveIncidentView(APIView):
#     """POST /api/emergency/<incident_id>/resolve/ — mark an incident as resolved.

#     Only accessible by a parent who is the designated parent_id on the incident.
#     """
#     permission_classes = [IsAuthenticated]

#     def post(self, request, incident_id):
#         user_role = getattr(request.user, 'role', '')
#         is_admin = getattr(request.user, 'is_staff', False) or getattr(request.user, 'is_superuser', False)
#         user_id = str(request.user.id)

#         logger.info(f"[RESOLVE] User {user_id} (role={user_role}, admin={is_admin}) attempting to resolve incident {incident_id}")

#         # Only parents and admins can resolve incidents
#         if user_role != 'parent' and not is_admin:
#             logger.warning(f"[RESOLVE] User {user_id} denied: not parent or admin (role={user_role})")
#             return Response(
#                 {"error": "Only parents and admins can resolve incidents."},
#                 status=status.HTTP_403_FORBIDDEN
#             )

#         incident = Incident.objects(id=incident_id).first()
#         if not incident:
#             logger.warning(f"[RESOLVE] Incident {incident_id} not found")
#             return Response(
#                 {"error": "Incident not found."},
#                 status=status.HTTP_404_NOT_FOUND
#             )

#         incident_parent_id = str(incident.parent_id.id) if incident.parent_id else None
#         logger.info(f"[RESOLVE] Incident parent_id: {incident_parent_id}, requesting user: {user_id}")

#         # Parents can only resolve their own incidents; admins can resolve any
#         if user_role == 'parent' and incident_parent_id != user_id:
#             logger.warning(f"[RESOLVE] Parent {user_id} denied: not owner of incident (owner={incident_parent_id})")
#             return Response(
#                 {"error": "You are not authorised to resolve this incident."},
#                 status=status.HTTP_403_FORBIDDEN
#             )

#         if incident.status == 'resolved':
#             logger.info(f"[RESOLVE] Incident {incident_id} already resolved")
#             return Response(
#                 {"message": "Incident is already resolved."},
#                 status=status.HTTP_200_OK
#             )

#         from django.utils import timezone as tz
#         incident.status = 'resolved'
#         incident.resolved_by = request.user
#         incident.resolved_at = tz.now()
#         incident.save()

#         logger.info(f"[RESOLVE] Incident {incident_id} successfully resolved by {user_id}")
#         return Response({
#             "message": "Incident marked as resolved.",
#             "incident_id": str(incident.id),
#             "resolved_at": incident.resolved_at.isoformat()
#         }, status=status.HTTP_200_OK)


# class InitiateCallView(APIView):
#     """POST /api/emergency/initiate-call/ — initiate an Agora call and notify receiver."""
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         caller = request.user
#         receiver_id = request.data.get('child_id') # الأي دي بتاع الطرف التاني (الابن)

#         if not receiver_id:
#             return Response({"error": "child_id is required."}, status=status.HTTP_400_BAD_REQUEST)

#         # 1. البحث عن المستخدم بالطريقة المتوافقة مع باقي الملف
#         receiver = User.objects(id=receiver_id).first()
#         if not receiver:
#             return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)

#         # 2. تكوين اسم غرفة مميز للمكالمة دي
#         channel_name = f"family_call_{caller.id}_{receiver.id}"

#         # 3. توليد التوكن بتاع Agora
#         token = generate_agora_token(channel_name)

#         # 4. إرسال الإشعار لموبايل الطرف التاني (لو عنده FCM Token)
#         receiver_fcm_token = getattr(receiver, 'fcm_token', None)

#         if receiver_fcm_token:
#             try:
#                 # بنبعت الـ Data كـ Strings عشان الموبايل يفهمها
#                 message = messaging.Message(
#                     data={
#                         'type': 'incoming_call',
#                         'channel_name': str(channel_name),
#                         'token': str(token),
#                         'caller_name': str(caller.full_name or caller.email)
#                     },
#                     token=receiver_fcm_token,
#                 )
#                 response = messaging.send(message)
#                 logger.info(f"[CALL] Notification sent successfully: {response}")
#             except Exception as e:
#                 logger.error(f"[CALL] Error sending Firebase notification: {e}")
#         else:
#             logger.warning(f"[CALL] User {receiver.id} has no FCM token saved.")

#         # 5. بنرد على الأب بالبيانات عشان يفتح المكالمة من عنده
#         return Response({
#             "message": "Call initiated",
#             "channel_name": channel_name,
#             "token": token
#         }, status=status.HTTP_200_OK)

# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from rest_framework.permissions import IsAuthenticated

# from emergency.models import Incident
# from shared.utils import send_push_notification


# class EmergencyAlertView(APIView):
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         """POST /api/emergency/ — trigger a manual SOS alert"""
#         data = request.data
#         parent_id = data.get('parent_id')
#         message = data.get('message', 'Emergency Alert triggered!')
#         location = data.get('location')  # must be [longitude, latitude]

#         if  not location:
#             return Response(
#                 {"error": "parent_id and location [lon, lat] are required."},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
#         alert.save()

#         send_push_notification(
#             parent_id=parent_id,
#             title="Emergency Alert!",
#             body=message,
#             data={
#                 "alert_id": str(alert.id),
#                 "lat": str(location[1]),
#                 "lon": str(location[0])
#             }
#         )

#         return Response({
#             "message": "Emergency alert triggered successfully.",
#             "alert_id": str(alert.id)
#         }, status=status.HTTP_201_CREATED)


# class EmergencyHistoryView(APIView):
#     permission_classes = [IsAuthenticated]

#     def get(self, request):
#         if request.user.role == 'parent':
#             child_ids = [dep.id for dep in request.user.linked_dependents]
#             incidents = Incident.objects(
#                 user_id__in=child_ids).order_by('-created_at')
#         else:
#             incidents = Incident.objects(
#                 user_id=request.user).order_by('-created_at')

#         incidents_data = [
#             {
#                 "id":        str(inc.id),
#                 "type":      inc.type,
#                 "message":   inc.ai_perception,
#                 "location":  inc.location,
#                 "created_at": inc.created_at.isoformat(),
#                 "status":    inc.status,
#                 "user_id":   str(inc.user_id.id) if inc.user_id else None
#             }
#             for inc in incidents
#         ]

#         return Response(incidents_data, status=status.HTTP_200_OK)


class NotificationsView(APIView):
    """
    GET /api/emergency/notifications/ — combined feed of recent calls + incidents
    for the authenticated user (Facebook-style bell feed).
    Auto-resolves notifications older than 24 hours; excludes seen ones from count.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        limit = 20
        from django.utils import timezone as tz
        from datetime import timedelta
        cutoff = tz.now() - timedelta(hours=24)

        seen_set = set(getattr(request.user, 'seen_notifications', []) or [])
        results = []

        # 1. Recent calls involving the user (within 24h)
        calls = CallRecord.objects(
            Q(caller=request.user) | Q(receiver=request.user),
            started_at__gte=cutoff,
        ).order_by('-started_at')[:limit]

        for call in calls:
            is_missed = call.status in ('missed', 'initiated', 'ringing')
            other = call.caller if call.receiver == request.user else call.receiver
            cid = str(call.id)
            results.append({
                'id': cid,
                'type': 'missed_call' if is_missed else 'call',
                'other_user_id': str(other.id) if other else None,
                'other_user_name': other.full_name if other else 'Unknown',
                'other_user_email': other.email if other else '',
                'message': f"{'Missed call' if is_missed else 'Call'} from {other.full_name if other else 'Unknown'}",
                'timestamp': call.started_at.isoformat() if call.started_at else None,
                'status': call.status,
                'seen': cid in seen_set,
            })

        # 2. Active incidents involving the user or their dependents (within 24h)
        caregiver_rels = UserRelationship.objects(caregiver_id=request.user)
        caregiver_dependent_ids = [str(rel.dependent_id.id) for rel in caregiver_rels]
        involved_ids = [str(request.user.id)] + caregiver_dependent_ids
        involved_users = User.objects(id__in=involved_ids)

        incidents = Incident.objects(
            user_id__in=involved_users,
            created_at__gte=cutoff,
        ).order_by('-created_at')[:limit]

        for inc in incidents:
            subject = inc.user_id
            iid = str(inc.id)
            results.append({
                'id': iid,
                'type': 'alert',
                'other_user_id': str(subject.id) if subject else None,
                'other_user_name': subject.full_name if subject else 'Unknown',
                'other_user_email': subject.email if subject else '',
                'message': f"{'Active' if inc.status == 'active' else 'Resolved'} alert for {subject.full_name if subject else 'a user'}",
                'timestamp': inc.created_at.isoformat() if inc.created_at else None,
                'status': inc.status,
                'seen': iid in seen_set,
            })

        # Sort combined feed by timestamp descending
        results.sort(key=lambda r: r['timestamp'] or '', reverse=True)

        return Response({
            'notifications': results[:limit],
            'unseen_count': sum(1 for r in results if not r['seen']),
        }, status=status.HTTP_200_OK)


class MarkNotificationsSeenView(APIView):
    """
    POST /api/emergency/notifications/mark-seen/ — mark notifications as seen.
    Body: { "ids": ["id1", "id2", ...] }
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ids = request.data.get('ids', [])
        if not isinstance(ids, list) or not ids:
            return Response({'error': 'ids must be a non-empty list.'}, status=status.HTTP_400_BAD_REQUEST)

        seen = set(getattr(request.user, 'seen_notifications', []) or [])
        for nid in ids:
            seen.add(str(nid))

        request.user.seen_notifications = list(seen)
        request.user.save()
        return Response({'message': f'{len(ids)} notifications marked as seen.'}, status=status.HTTP_200_OK)