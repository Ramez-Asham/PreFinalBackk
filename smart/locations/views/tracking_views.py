from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from locations.models import LocationLog
from users.models import User
from locations.serializers import LocationUpdateSerializer
from shared.permissions import IsChild, IsParentOrAdmin
from locations.services.geofence import check_geofence


class LocationUpdateView(APIView):
    """
    POST /api/location/update/
    Only accessible by users with IsChild permission.
    Accepts coordinates and saves to LocationLog.
    """
    permission_classes = [IsChild]

    def post(self, request):
        serializer = LocationUpdateSerializer(data=request.data)
        if serializer.is_valid():
            lng = serializer.validated_data['lng']
            lat = serializer.validated_data['lat']
            is_safe = check_geofence(request.user.id, lng, lat)

            # Check previous state to avoid spamming alerts
            previous_log = LocationLog.objects(
                user_id=request.user.id).order_by('-timestamp').first()
            was_safe = previous_log.is_safe if previous_log else True

            point = {'type': 'Point', 'coordinates': [lng, lat]}
            log = LocationLog(user_id=request.user.id,
                              point=point, is_safe=is_safe)
            log.save()

            # If child transitioned from safe to unsafe, trigger alert
            if was_safe and not is_safe:
                from shared.utils import send_push_notification
                parents = User.objects(linked_dependents=request.user.email)
                child_name = request.user.full_name or "Your child"

                for parent in parents:
                    send_push_notification(
                        parent_id=str(parent.id),
                        title="Safe Zone Alert",
                        body=f"{child_name} has left the safe zone!",
                        data={"type": "safe_zone_alert",
                              "child_id": str(request.user.id)}
                    )

            return Response({
                "message": "Location updated successfully.",
                "is_safe": is_safe
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LocationRetrieveView(APIView):
    """
    GET /api/location/child/<str:child_id>/
    Only accessible by IsParentOrAdmin.
    Verifies parent owns the child before returning the latest GeoPoint.
    """
    permission_classes = [IsParentOrAdmin]

    def get(self, request, child_id):
        if request.user.role == 'parent':
            child_ref = User.objects(id=child_id).first()
            if not child_ref or child_ref.email not in request.user.linked_dependents:
                return Response({"error": "Unauthorized to view this child's location."},
                                status=status.HTTP_403_FORBIDDEN)

        child = User.objects(id=child_id).first()
        latest_log = LocationLog.objects(user_id=child).order_by('-timestamp').first()

        if not latest_log:
            return Response({"error": "No location data found for this child."},
                            status=status.HTTP_404_NOT_FOUND)

        coords = latest_log.point.get('coordinates', [])
        return Response({
            "child_id": child_id,
            "timestamp": latest_log.timestamp,
            "lng": coords[0] if len(coords) > 0 else None,
            "lat": coords[1] if len(coords) > 1 else None
        }, status=status.HTTP_200_OK)
