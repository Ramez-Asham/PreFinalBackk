from rest_framework import serializers
from users.models import User
from .models import LocationLog, SafeZone


class LocationLogSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    user_id = serializers.CharField()

    lng = serializers.FloatField(write_only=True)
    lat = serializers.FloatField(write_only=True)

    coordinates = serializers.SerializerMethodField(read_only=True)
    timestamp = serializers.DateTimeField(read_only=True)

    def get_coordinates(self, obj):
        return obj.point.get('coordinates', []) if isinstance(obj.point, dict) else obj.point

    def create(self, validated_data):
        user_id = validated_data.pop('user_id')
        lng = validated_data.pop('lng')
        lat = validated_data.pop('lat')

        user = User.objects(id=user_id).first()
        if not user:
            raise serializers.ValidationError({"user_id": "User not found."})

        point = {'type': 'Point', 'coordinates': [lng, lat]}
        log = LocationLog(user_id=user, point=point)
        return log.save()


class LocationUpdateSerializer(serializers.Serializer):
    """Specifically for the child app sending coordinates"""
    lng = serializers.FloatField()
    lat = serializers.FloatField()


class SafeZoneSerializer(serializers.Serializer):
    id = serializers.CharField(read_only=True)
    dependent_email = serializers.EmailField()
    lng = serializers.FloatField(write_only=True)
    lat = serializers.FloatField(write_only=True)
    radius = serializers.IntegerField(min_value=50)
    zone_name = serializers.CharField()
    created_at = serializers.DateTimeField(read_only=True)

    coordinates = serializers.SerializerMethodField(read_only=True)

    def get_coordinates(self, obj):
        return obj.center.get('coordinates', []) if isinstance(obj.center, dict) else obj.center

    def create(self, validated_data):
        lng = validated_data.pop('lng')
        lat = validated_data.pop('lat')
        dependent_email = validated_data.pop('dependent_email').lower()

        dependent = User.objects(email=dependent_email).first()
        if not dependent:
            raise serializers.ValidationError(
                {"dependent_email": "User with that email not found."})

        point = {'type': 'Point', 'coordinates': [lng, lat]}
        zone = SafeZone(dependent_id=dependent, center=point, **validated_data)
        return zone.save()


class LinkChildSerializer(serializers.Serializer):
    dependent_email = serializers.EmailField()

    def validate_dependent_email(self, value):
        user = User.objects(email=value.lower()).first()
        if not user:
            raise serializers.ValidationError("User with that email not found.")
        return value.lower()
