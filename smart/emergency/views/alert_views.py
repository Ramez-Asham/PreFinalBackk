from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from emergency.models import Incident
from shared.utils import send_push_notification


class EmergencyAlertView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """POST /api/emergency/ — trigger a manual SOS alert"""
        data = request.data
        parent_id = data.get('parent_id')
        message = data.get('message', 'Emergency Alert triggered!')
        location = data.get('location')  # must be [longitude, latitude]

        if not parent_id or not location:
            return Response(
                {"error": "parent_id and location [lon, lat] are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        alert = Incident(user_id=request.user, parent_id=parent_id,
                         message=message,
                         location=location,
                         status='active'
                         )
        alert.save()

        send_push_notification(
            parent_id=parent_id,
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
            child_ids = [dep.id for dep in request.user.linked_dependents]
            incidents = Incident.objects(
                user_id__in=child_ids).order_by('-created_at')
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
