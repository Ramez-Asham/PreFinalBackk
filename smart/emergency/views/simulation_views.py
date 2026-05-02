from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from locations.models import SafeZone
from emergency.services.alert_service import check_geofence_and_alert

class SimulateLocationView(APIView):
    """POST /api/emergency/simulate-location/ — for testing geofence without a real phone"""

    def post(self, request):
        child_id  = request.data.get('child_id')
        parent_id = request.data.get('parent_id')
        location  = request.data.get('location')  # [lon, lat]

        if not all([child_id, parent_id, location]):
            return Response(
                {"error": "child_id, parent_id, and location are required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        is_safe, alert = check_geofence_and_alert(child_id, parent_id, location)

        if is_safe:
            return Response({
                "status": "safe",
                "message": "Child is within the safe zone."
            })
        else:
            return Response({
                "status":    "alert",
                "message":   "Child has exited safe zone. Alert sent to parent.",
                "alert_id":  str(alert.id)
            }, status=status.HTTP_201_CREATED)


