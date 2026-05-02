import mongoengine as me
from django.utils import timezone
from users.models import User

# ── 7. OBSTACLE LOGS (AI Processing) ────────────────────


class ObstacleLog(me.Document):
    user_id = me.ReferenceField(
        User, required=False, reverse_delete_rule=me.CASCADE)
    detected_labels = me.ListField(me.StringField(), required=True)
    confidence = me.FloatField(min_value=0.0, max_value=1.0)
    image_description = me.StringField()
    log_type = me.StringField()
    timestamp = me.DateTimeField(default=timezone.now, required=True)

    meta = {
        'collection': 'obstacle_logs',
        'indexes': [
            {'fields': ['user_id', '-timestamp']},
            # TTL 30 days
            {'fields': ['timestamp'], 'expireAfterSeconds': 2592000}
        ]
    }
