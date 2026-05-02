import mongoengine as me
from django.utils import timezone
from users.models import User

# ── 1. LOCATION LOGS ─────────────────────────────────────


class LocationLog(me.Document):
    user_id = me.ReferenceField(
        User, required=True, reverse_delete_rule=me.CASCADE)
    point = me.PointField(required=True)  # GeoJSON point [lng, lat]
    timestamp = me.DateTimeField(default=timezone.now, required=True)
    is_safe = me.BooleanField(default=True)

    meta = {
        'collection': 'location_logs',
        'indexes': [
            # Create 2dsphere index automatically
            {'fields': ['point'], 'cls': False},
            {'fields': ['user_id', '-timestamp']},
            # TTL 90 days
            {'fields': ['timestamp'], 'expireAfterSeconds': 7776000}
        ]
    }


# ── 2. SAFE ZONES ────────────────────────────────────────
class SafeZone(me.Document):
    dependent_id = me.ReferenceField(
        User, required=True, reverse_delete_rule=me.CASCADE)
    center = me.PointField(required=True)  # GeoJSON point [lng, lat]
    radius = me.IntField(min_value=50, required=True)  # Radius in meters
    zone_name = me.StringField(required=True)
    created_at = me.DateTimeField(default=timezone.now, required=True)

    meta = {
        'collection': 'safe_zones',
        'indexes': [
            {'fields': ['center'], 'cls': False},  # 2dsphere index
            'dependent_id'
        ]
    }
