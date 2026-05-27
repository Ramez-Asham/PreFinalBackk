from locations.models import SafeZone, LocationLog
from users.models import User
from emergency.models import Incident
from shared.utils import send_push_notification
from django.utils import timezone
from mongoengine import Q


def check_geofence(user_id, lng, lat):
    """
    Check if user is inside ANY of their safe zones.
    Returns True if safe, False if outside.
    """
    user = User.objects(id=user_id).first()
    if not user:
        return True  # no user = assume safe

    # get all safe zones for this child
    safe_zones = SafeZone.objects(dependent_id=user)

    if not safe_zones:
        return True  # no zones defined = assume safe

    for zone in safe_zones:
        center_coords = zone.center.get('coordinates', [])
        if not center_coords:
            continue

        zone_lng, zone_lat = center_coords[0], center_coords[1]
        distance = haversine(lng, lat, zone_lng, zone_lat)

        if distance <= zone.radius:
            return True  # inside at least one zone

    return False  # outside all zones


def haversine(lng1, lat1, lng2, lat2):
    """
    Calculate distance in meters between two GPS points.
    """
    from math import radians, sin, cos, sqrt, atan2

    R = 6371000  # Earth radius in meters

    lat1, lat2 = radians(lat1), radians(lat2)
    dlat = radians(lat2 - lat1)
    dlng = radians(lng2 - lng1)

    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlng/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))

    return R * c


def trigger_geofence_alert(user, lng, lat):
    """
    Called when child exits safe zone.
    Creates an Incident and notifies all linked parents.
    """
    # Find all linked parents
    parents = User.objects(Q(linked_dependents=user.email) | Q(linked_parents=user.email))
    
    # The Incident model requires a parent_id. We'll use the first one as primary.
    primary_parent = parents.first()
    if not primary_parent:
        print(f"[ALERT ERROR] No parents found for {user.email}. Cannot record incident.")
        return None

    # Create incident
    incident = Incident(
        user_id      = user,
        parent_id    = primary_parent,
        location     = {'type': 'Point', 'coordinates': [lng, lat]},
        status       = 'active',
    )
    # Extra metadata (saved because Incident model has strict=False)
    incident.type = 'geofence'
    incident.ai_perception = f'{user.full_name} has left the safe zone.'
    
    try:
        incident.save()
    except Exception as e:
        print(f"[ALERT ERROR] Failed to save incident: {e}")
        return None

    # Notify all linked parents
    for parent in parents:
        send_push_notification(
            parent_id = str(parent.id),
            title     = '⚠️ Safe Zone Alert!',
            body      = f'{user.full_name or "Your child"} has left the safe zone!',
            data      = {
                'type':       'geofence_alert',
                'child_id':   str(user.id),
                'incident_id': str(incident.id),
                'lat':        str(lat),
                'lon':        str(lng),
            }
        )

    return incident