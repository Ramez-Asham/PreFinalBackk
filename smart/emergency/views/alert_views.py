from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from emergency.models import Incident
from users.models import User
from shared.utils import send_push_notification


class EmergencyAlertView(APIView):
    """POST /api/emergency/ — trigger an SOS alert automatically via location."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        data = request.data
        parent_id = data.get('parent_id')   # optional — auto-resolved if omitted
        location = data.get('location')     # [longitude, latitude]

        if not location or not isinstance(location, list) or len(location) != 2:
            return Response(
                {"error": "location is required as [longitude, latitude]."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # ── Resolve parent ────────────────────────────────────────────
        if parent_id:
            parent = User.objects(id=parent_id).first()
            if not parent:
                return Response(
                    {"error": "Parent user not found."},
                    status=status.HTTP_404_NOT_FOUND
                )
        else:
            # Auto-find from the child's linked_parents list
            parent_emails = getattr(request.user, 'linked_parents', [])
            if not parent_emails:
                return Response(
                    {"error": "No parents linked to your account. Ask your parent to link you first."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            parent = User.objects(email__in=parent_emails).first()
            if not parent:
                return Response(
                    {"error": "Linked parent account not found in database."},
                    status=status.HTTP_404_NOT_FOUND
                )
        # ─────────────────────────────────────────────────────────────

        alert = Incident(
            user_id=request.user,
            parent_id=parent,
            location={'type': 'Point', 'coordinates': location},
            status='active'
        )
        alert.save()

        send_push_notification(
            parent_id=str(parent.id),
            title="SOS Emergency Alert!",
            body=f"{request.user.full_name or 'Your dependent'} has triggered an emergency alert.",
            data={
                "alert_id": str(alert.id),
                "lat": str(location[1]),
                "lon": str(location[0])
            }
        )

        return Response({
            "message": "Emergency alert triggered successfully.",
            "alert_id": str(alert.id),
            "parent_id": str(parent.id),
        }, status=status.HTTP_201_CREATED)



class EmergencyHistoryView(APIView):
    """GET /api/emergency/history/ — fetch alert history for the authenticated user.

    - Parents  → all alerts where user_id is one of their linked_dependents.
    - Children / others → their own alerts only.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_role = getattr(request.user, 'role', '')

        if user_role == 'parent':
            # linked_dependents stores emails — resolve them to User objects first
            dependent_emails = getattr(request.user, 'linked_dependents', [])
            child_users = User.objects(email__in=dependent_emails)
            incidents = Incident.objects(
                user_id__in=list(child_users)
            ).order_by('-created_at')
        else:
            incidents = Incident.objects(
                user_id=request.user
            ).order_by('-created_at')

        data = []
        for inc in incidents:
            data.append({
                "id":         str(inc.id),
                "user_id":    str(inc.user_id.id) if inc.user_id else None,
                "parent_id":  str(inc.parent_id.id) if inc.parent_id else None,
                "location":   inc.location,
                "status":     inc.status,
                "created_at": inc.created_at.isoformat() if inc.created_at else None,
                "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
            })

        return Response(data, status=status.HTTP_200_OK)


class ResolveIncidentView(APIView):
    """POST /api/emergency/<incident_id>/resolve/ — mark an incident as resolved.

    Only accessible by a parent who is the designated parent_id on the incident.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, incident_id):
        if getattr(request.user, 'role', '') != 'parent':
            return Response(
                {"error": "Only parents can resolve incidents."},
                status=status.HTTP_403_FORBIDDEN
            )

        incident = Incident.objects(id=incident_id).first()
        if not incident:
            return Response(
                {"error": "Incident not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Ensure the requesting parent owns this incident
        if str(incident.parent_id.id) != str(request.user.id):
            return Response(
                {"error": "You are not authorised to resolve this incident."},
                status=status.HTTP_403_FORBIDDEN
            )

        if incident.status == 'resolved':
            return Response(
                {"message": "Incident is already resolved."},
                status=status.HTTP_200_OK
            )

        from django.utils import timezone as tz
        incident.status = 'resolved'
        incident.resolved_by = request.user
        incident.resolved_at = tz.now()
        incident.save()

        return Response({
            "message": "Incident marked as resolved.",
            "incident_id": str(incident.id),
            "resolved_at": incident.resolved_at.isoformat()
        }, status=status.HTTP_200_OK)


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