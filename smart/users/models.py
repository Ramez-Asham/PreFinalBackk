from typing import ClassVar
import mongoengine as me
from mongoengine.queryset import QuerySet
from django.utils import timezone

# ── 1. USERS ─────────────────────────────────────────────


class User(me.Document):
    objects: ClassVar[QuerySet]

    ROLE_CHOICES = ('visually_impaired', 'child', 'parent', 'admin')

    full_name = me.StringField(max_length=150)
    email = me.EmailField(unique=True, sparse=True)
    password = me.StringField()  # Hashed or null if Google OAuth
    google_id = me.StringField(unique=True, sparse=True)
    avatar = me.StringField(default=None)
    role = me.StringField(choices=ROLE_CHOICES, required=True)
    phone_number = me.StringField()
    fcm_token = me.StringField()
    expo_push_token = me.StringField()
    is_active = me.BooleanField(default=True)

    # Relationships (by email, not ID)
    emergency_contacts = me.ListField(me.EmailField())  # List of email addresses
    linked_dependents = me.ListField(me.EmailField())  # List of dependent emails
    linked_parents = me.ListField(me.EmailField())  # List of parent emails
    seen_notifications = me.ListField(me.StringField())  # IDs of seen call/incident notifications

    created_at = me.DateTimeField(default=timezone.now, required=True)
    updated_at = me.DateTimeField()

    @property
    def is_authenticated(self):
        return True

    meta = {
        'strict': False ,
        'collection': 'users',
        'indexes': [
            {'fields': ['email'], 'unique': True, 'sparse': True},
            {'fields': ['google_id'], 'unique': True, 'sparse': True},
            {'fields': ['fcm_token'], 'sparse': True},
            {'fields': ['expo_push_token'], 'sparse': True},
            {'fields': ['role']}
        ]
    }

# ── 2. DEPENDENT PROFILES ────────────────────────────────


class DependentProfile(me.Document):
    ROLE_CHOICES = ('visually_impaired', 'child', 'elderly', 'user', 'admin', 'parent')

    user_id = me.ReferenceField(
        User, required=True, reverse_delete_rule=me.CASCADE)
    parent_id = me.ReferenceField(User, required=True)
    profile_type = me.StringField(
        choices=ROLE_CHOICES, default='child', required=True)
    age = me.IntField(min_value=1)
    tracking_enabled = me.BooleanField(default=True, required=True)

    created_at = me.DateTimeField(default=timezone.now, required=True)
    updated_at = me.DateTimeField()

    meta = {
        'collection': 'dependent_profiles',
        'indexes': [
            {'fields': ['user_id', 'parent_id'], 'unique': True},
            'user_id',
            'parent_id'
        ]
    }


class UserRelationship(me.Document):
    # 'caregiver' is the one watching, 'dependent' is the one being watched
    caregiver_id = me.ReferenceField(
        User, required=True, reverse_delete_rule=me.CASCADE)
    dependent_id = me.ReferenceField(
        User, required=True, reverse_delete_rule=me.CASCADE)
    relationship_type = me.StringField(
        choices=('parent', 'guardian', 'caregiver', 'linked'), required=True)

    # Permissions: Can this caregiver see location? Can they edit safe zones?
    can_track = me.BooleanField(default=True)
    can_manage_alerts = me.BooleanField(default=True)

    meta = {
        'collection': 'user_relationships',
        'indexes': [('caregiver_id', 'dependent_id')]
    }
