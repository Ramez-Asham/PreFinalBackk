import mongoengine as me
from django.utils import timezone
from users.models import User


class Incident(me.Document):
    TYPE_CHOICES = ('manual', 'automatic', 'geofence')
    STATUS_CHOICES = ('pending', 'sent', 'resolved', 'active')

    user_id = me.ReferenceField(
        User, required=True, reverse_delete_rule=me.CASCADE)
    parent_id = me.ReferenceField(User)
    message = me.StringField()
    location = me.PointField()  # GeoJSON snapshot

    type = me.StringField(choices=TYPE_CHOICES, default='manual')
    ai_perception = me.StringField()
    audio_action = me.StringField()
    status = me.StringField(choices=STATUS_CHOICES,
                            default='pending', required=True)
    created_at = me.DateTimeField(default=timezone.now, required=True)
    resolved_by = me.ReferenceField(User)
    resolution_notes = me.StringField()
    resolved_at = me.DateTimeField()

    meta = {
        'collection': 'incidents',
        'strict': False,
        'indexes': [
            {'fields': ['user_id', '-created_at']},
            {'fields': ['parent_id', '-created_at']},
            'status',
            {'fields': ['location'], 'sparse': True,
                'cls': False}  # 2dsphere index
        ]
    }
