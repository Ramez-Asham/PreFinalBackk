import mongoengine as me
from django.utils import timezone
from users.models import User


class Incident(me.Document):
    STATUS_CHOICES = ('active', 'resolved')

    # Who sent the alert and who receives it
    user_id = me.ReferenceField(
        User, required=True, reverse_delete_rule=me.CASCADE)
    parent_id = me.ReferenceField(User, required=False)

    # GeoJSON Point snapshot at alert time — { type: "Point", coordinates: [lon, lat] }
    location = me.PointField(required=True)

    # Lifecycle
    status = me.StringField(
        choices=STATUS_CHOICES, default='active', required=True)
    created_at = me.DateTimeField(default=timezone.now, required=True)

    # Resolution tracking
    resolved_by = me.ReferenceField(User)
    resolved_at = me.DateTimeField()

    meta = {
        'collection': 'incidents',
        'strict': False,
        'indexes': [
            {'fields': ['user_id', '-created_at']},
            {'fields': ['parent_id', '-created_at']},
            'status',
            {'fields': ['location'], 'sparse': True, 'cls': False}  # 2dsphere
        ]
    }


class CallRecord(me.Document):
    STATUS_CHOICES = (
        'initiated',
        'ringing',
        'answered',
        'ended',
        'missed',
        'failed',
    )

    caller = me.ReferenceField(User, required=True, reverse_delete_rule=me.CASCADE)
    receiver = me.ReferenceField(User, required=True, reverse_delete_rule=me.CASCADE)
    channel_name = me.StringField(required=True)
    status = me.StringField(choices=STATUS_CHOICES, default='initiated', required=True)
    started_at = me.DateTimeField(default=timezone.now, required=True)
    answered_at = me.DateTimeField()
    ended_at = me.DateTimeField()
    duration_seconds = me.IntField(default=0, min_value=0)
    end_reason = me.StringField()
    notification_sent = me.BooleanField(default=False)
    notification_error = me.StringField()

    meta = {
        'collection': 'call_records',
        'indexes': [
            {'fields': ['caller', '-started_at']},
            {'fields': ['receiver', '-started_at']},
            {'fields': ['channel_name']},
            'status',
        ]
    }
