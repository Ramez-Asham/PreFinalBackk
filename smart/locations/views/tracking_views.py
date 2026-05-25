# locations/views/tracking_views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from locations.models import LocationLog, SafeZone
from users.models import User
from locations.serializers import LocationUpdateSerializer, SafeZoneSerializer
from locations.services.geofence import check_geofence, trigger_geofence_alert
from mongoengine.errors import ValidationError
from emergency.views.alert_views import _users_are_linked


class LocationUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LocationUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        lng = serializer.validated_data['lng']
        lat = serializer.validated_data['lat']

        # Check geofence
        try:
            is_safe = check_geofence(str(request.user.id), lng, lat)
        except Exception as e:
            return Response({"error": f"Geofence check failed: {str(e)}"}, status=500)

        # Check previous state to avoid alert spam
        previous_log = LocationLog.objects(
            user_id=request.user
        ).order_by('-timestamp').first()
        was_safe = previous_log.is_safe if previous_log else True

        # Save location log
        try:
            log = LocationLog(
                user_id=request.user,
                point={'type': 'Point', 'coordinates': [lng, lat]},
                is_safe=is_safe
            )
            log.save()
        except Exception as e:
            return Response({"error": f"Failed to save location: {str(e)}"}, status=500)

        # Trigger alert only on safe → unsafe transition
        incident = None
        if was_safe and not is_safe:
            try:
                incident = trigger_geofence_alert(request.user, lng, lat)
            except Exception as e:
                # Don't fail the whole request if alert fails
                print(f"[ALERT ERROR] {e}")

        response_data = {
            'message': 'Location updated.',
            'is_safe': is_safe,
        }
        if incident:
            response_data['alert'] = 'Geofence alert triggered!'
            response_data['incident_id'] = str(incident.id)

        return Response(response_data, status=status.HTTP_201_CREATED)


class LocationRetrieveView(APIView):
    """
    GET /locations/location/child/<child_id>/
    Verifies linkage before returning location.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, child_id):
        # Resolve child
        try:
            child = User.objects(id=child_id).first()
        except ValidationError:
            return Response(
                {"error": "Invalid user ID format."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not child:
            return Response(
                {"error": "User not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Verify user is linked
        is_admin = getattr(request.user, 'is_staff', False) or getattr(request.user, 'is_superuser', False) or getattr(request.user, 'role', '') == 'admin'
        if not is_admin and str(request.user.id) != str(child.id) and not _users_are_linked(request.user, child):
            return Response(
                {"error": "Unauthorized to view this user's location."},
                status=status.HTTP_403_FORBIDDEN
            )

        # Get latest location
        latest_log = LocationLog.objects(
            user_id=child
        ).order_by('-timestamp').first()

        # Get safe zones for this child
        zones = SafeZone.objects(dependent_id=child)
        zones_data = SafeZoneSerializer(zones, many=True).data

        # No location yet — still return 200 with nulls
        if not latest_log:
            return Response({
                "child_id":   child_id,
                "child_name": child.full_name,
                "timestamp":  None,
                "lng":        None,
                "lat":        None,
                "is_safe":    None,
                "safe_zones": zones_data,
            }, status=status.HTTP_200_OK)

        coords = latest_log.point.get('coordinates', []) \
            if isinstance(latest_log.point, dict) else []

        return Response({
            "child_id":   child_id,
            "child_name": child.full_name,
            "timestamp":  latest_log.timestamp.isoformat(),   # ← string for frontend
            "lng":        coords[0] if len(coords) > 0 else None,
            "lat":        coords[1] if len(coords) > 1 else None,
            "is_safe":    latest_log.is_safe,
            "safe_zones": zones_data,
        }, status=status.HTTP_200_OK)