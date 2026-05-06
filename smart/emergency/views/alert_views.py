from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from emergency.models import Incident
from users.models import User
from shared.utils import send_push_notification


class EmergencyAlertView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):

        data = request.data
        parent_email = data.get('parent_email')
        message = data.get('message', 'Emergency Alert triggered!')
        location = data.get('location')  # must be [longitude, latitude]

        print(f"[EMERGENCY] Request data: parent_email={parent_email}, location={location}, linked_parents={request.user.linked_parents}")

        # If no parent_email provided, use first linked parent
        if not parent_email and request.user.linked_parents:
            parent_email = request.user.linked_parents[0]
        
        if not parent_email or not location:
            error_msg = "parent_email and location [lon, lat] are required, or link to a parent first."
            print(f"[EMERGENCY] Bad request: {error_msg}")
            return Response(
                {"error": error_msg},
                status=status.HTTP_400_BAD_REQUEST
            )

        parent = User.objects(email=parent_email.lower()).first()
        if not parent:
            return Response({"error": "Parent with that email not found."},
                            status=status.HTTP_404_NOT_FOUND)

        alert = Incident(user_id=request.user, parent_id=parent,
                         message=message,
                         location=location,
                         status='active'
                         )
        alert.save()

        send_push_notification(
            parent_id=parent.id,
            title="Emergency Alert!",
            body=message,
            data={
                "alert_id": str(alert.id),
                "lat": str(location[1]),
                "lon": str(location[0])
            }
        )

        return Response({
            "message": "Emergency alert triggered successfully.",
            "alert_id": str(alert.id)
        }, status=status.HTTP_201_CREATED)


class EmergencyHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role == 'parent':
            # Get incidents for all linked dependents
            dependent_users = User.objects(email__in=request.user.linked_dependents)
            incidents = Incident.objects(
                user_id__in=dependent_users).order_by('-created_at')
        else:
            incidents = Incident.objects(
                user_id=request.user).order_by('-created_at')

        incidents_data = [
            {
                "id":        str(inc.id),
                "type":      inc.type,
                "message":   inc.ai_perception,
                "location":  inc.location,
                "created_at": inc.created_at.isoformat(),
                "status":    inc.status,
                "user_id":   str(inc.user_id.id) if inc.user_id else None
            }
            for inc in incidents
        ]

        return Response(incidents_data, status=status.HTTP_200_OK)
