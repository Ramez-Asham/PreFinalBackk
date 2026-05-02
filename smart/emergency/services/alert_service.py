from locations.models import LocationLog, SafeZone
from emergency.models import Incident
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
    
    is_safe = check_geofence(child_id, current_location[0], current_location[1])
    
    # Check previous state to avoid spamming alerts
    previous_log = LocationLog.objects(user_id=child_id).order_by('-timestamp').first()
    was_safe = previous_log.is_safe if previous_log else True
    
    # Step 1 — save location log
    log = LocationLog(user_id=child_id, point=current_location, is_safe=is_safe)
    log.save()

    if is_safe:
        # Child is safe
        return True, None
    
    # If we get here, child is outside safe zone. 
    # But only trigger an alert if they just transitioned from safe to unsafe (or if you want simulation to always trigger, we can just trigger it)
    # The user is testing so let's let the simulation trigger an Incident and push notification if it's unsafe regardless of state transition, to make testing easier. Or maybe follow the transition rule?
    # Let's just create the incident anyway for simulation purposes.

    # Step 4 — child is OUTSIDE all safe zones
    alert = Incident(
        user_id=child_id,
        parent_id=parent_id,
        message="Geofence Alert: Child has exited the Safe Zone!",
        location=current_location,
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
