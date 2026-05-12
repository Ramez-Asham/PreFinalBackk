from locations.models import LocationLog
from emergency.models import Incident
from users.models import User
from shared.utils import send_push_notification


def check_geofence_and_alert(child_id, parent_id, current_location):
    """
    1. Logs the child's current location.
    2. Checks if child is inside their safe zone.
    3. If outside — creates an Incident and sends FCM push.

    current_location: [longitude, latitude]  (longitude FIRST — GeoJSON standard)
    Returns: (is_safe: bool, alert: Incident or None)
    """
    from locations.services.geofence import check_geofence

    child = User.objects(id=child_id).first()
    parent = User.objects(id=parent_id).first()
    if not child or not parent:
        return True, None

    is_safe = check_geofence(
        child_id, current_location[0], current_location[1])

    # Save location log with GeoJSON point format
    log = LocationLog(
        user_id=child,
        point={'type': 'Point', 'coordinates': current_location},
        is_safe=is_safe
    )
    log.save()

    if is_safe:
        return True, None

    # Child is OUTSIDE all safe zones
    alert = Incident(
        user_id=child,
        parent_id=parent,
        location={'type': 'Point', 'coordinates': current_location},
        status="active"
    )
    alert.save()

    send_push_notification(
        parent_id=parent_id,
        title="Safe Zone Exit Detected",
        body="Your child has left the designated safe zone.",
        data={
            "alert_id": str(alert.id),
            "lat": str(current_location[1]),
            "lon": str(current_location[0])
        }
    )

    return False, alert
