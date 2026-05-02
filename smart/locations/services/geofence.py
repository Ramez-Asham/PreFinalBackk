from locations.models import SafeZone
import math


def check_geofence(child_id, lng, lat):
    EARTH_RADIUS_METERS = 6378100.0
    zones = SafeZone.objects(dependent_id=child_id)

    if not zones:
        return True  # no zones defined = consider safe

    for zone in zones:
        zone_coords = zone.center['coordinates']  # [lng, lat]
        zone_lng = zone_coords[0]
        zone_lat = zone_coords[1]

        # Haversine formula — calculates real distance in meters
        d_lat = math.radians(lat - zone_lat)
        d_lng = math.radians(lng - zone_lng)

        a = (math.sin(d_lat / 2) ** 2 +
             math.cos(math.radians(zone_lat)) *
             math.cos(math.radians(lat)) *
             math.sin(d_lng / 2) ** 2)

        distance_meters = 2 * EARTH_RADIUS_METERS * math.asin(math.sqrt(a))

        if distance_meters <= zone.radius:
            return True  # inside this zone = safe

    return False  # outside all zones = not safe
