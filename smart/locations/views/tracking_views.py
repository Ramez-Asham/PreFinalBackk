from cv2 import data
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from ultralytics import data
from rest_framework.permissions import IsAuthenticated
from locations.models import LocationLog, SafeZone
from users.models import User
from locations.serializers import LocationUpdateSerializer, SafeZoneSerializer
from shared.permissions import IsParentOrAdmin
from rest_framework.permissions import IsAuthenticated
from locations.services.geofence import check_geofence, trigger_geofence_alert

class LocationUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LocationUpdateSerializer(data=request.data)
        if serializer.is_valid():
            data = serializer.validated_data
            lng = data.get('lng')
            lat = data.get('lat')

            is_safe = check_geofence(request.user.id, lng, lat)

            # Check previous state
            previous_log = LocationLog.objects(
                user_id=request.user).order_by('-timestamp').first()
            was_safe = previous_log.is_safe if previous_log else True

            # Save location
            log = LocationLog(
                user_id = request.user,   # ← pass object not ID
                point   = {'type': 'Point', 'coordinates': [lng, lat]},
                is_safe = is_safe
            )
            log.save()

            # Trigger alert only when transitioning safe → unsafe
            incident = None
            if was_safe and not is_safe:
                incident = trigger_geofence_alert(request.user, lng, lat)

            response = {
                'message':  'Location updated.',
                'is_safe':  is_safe,
            }
            if incident:
                response['alert'] = 'Geofence alert triggered!'
                response['incident_id'] = str(incident.id)

            return Response(response, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class LocationRetrieveView(APIView):
    """
    GET /api/location/child/<str:child_id>/
    Only accessible by IsParentOrAdmin.
    Verifies parent owns the child before returning the latest GeoPoint
    and the child's SafeZones. Returns 200 even if no location data exists yet.
    """
    permission_classes = [IsParentOrAdmin]

    def get(self, request, child_id):
        child = User.objects(id=child_id).first()
        if not child:
            return Response({"error": "Child not found."},
                            status=status.HTTP_404_NOT_FOUND)

        if request.user.role == 'parent':
            if child.email not in request.user.linked_dependents:
                return Response({"error": "Unauthorized to view this child's location."},
                                status=status.HTTP_403_FORBIDDEN)

        latest_log = LocationLog.objects(user_id=child).order_by('-timestamp').first()

        zones = SafeZone.objects(dependent_id=child)
        zones_data = SafeZoneSerializer(zones, many=True).data

        if not latest_log:
            return Response({
                "child_id": child_id,
                "child_name": child.full_name,
                "timestamp": None,
                "lng": None,
                "lat": None,
                "safe_zones": zones_data,
            }, status=status.HTTP_200_OK)

        coords = latest_log.point.get('coordinates', [])
        return Response({
            "child_id": child_id,
            "child_name": child.full_name,
            "timestamp": latest_log.timestamp,
            "lng": coords[0] if len(coords) > 0 else None,
            "lat": coords[1] if len(coords) > 1 else None,
            "safe_zones": zones_data,
        }, status=status.HTTP_200_OK)
