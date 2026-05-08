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
    dependent_id = serializers.CharField(write_only=True)
    lng = serializers.FloatField(write_only=True)
    lat = serializers.FloatField(write_only=True)
    radius = serializers.IntegerField(min_value=50)
    zone_name = serializers.CharField()
    created_at = serializers.DateTimeField(read_only=True)

    coordinates = serializers.SerializerMethodField(read_only=True)
    latitude = serializers.SerializerMethodField(read_only=True)
    longitude = serializers.SerializerMethodField(read_only=True)
    name = serializers.SerializerMethodField(read_only=True)
    child_id = serializers.SerializerMethodField(read_only=True)

    def get_coordinates(self, obj):
        return obj.center.get('coordinates', []) if isinstance(obj.center, dict) else obj.center

    def get_latitude(self, obj):
        coords = obj.center.get('coordinates', []) if isinstance(obj.center, dict) else obj.center
        return coords[1] if len(coords) > 1 else None

    def get_longitude(self, obj):
        coords = obj.center.get('coordinates', []) if isinstance(obj.center, dict) else obj.center
        return coords[0] if len(coords) > 0 else None

    def get_name(self, obj):
        return obj.zone_name

    def get_child_id(self, obj):
        return str(obj.dependent_id.id) if obj.dependent_id else None

    def create(self, validated_data):
        lng = validated_data.pop('lng')
        lat = validated_data.pop('lat')
        dependent_id = validated_data.pop('dependent_id')

        dependent = User.objects(id=dependent_id).first()
        if not dependent:
            raise serializers.ValidationError(
                {"dependent_id": "User with that ID not found."})

        point = {'type': 'Point', 'coordinates': [lng, lat]}
        zone = SafeZone(dependent_id=dependent, center=point, **validated_data)
        return zone.save()

    def update(self, instance, validated_data):
        if 'lng' in validated_data and 'lat' in validated_data:
            lng = validated_data.pop('lng')
            lat = validated_data.pop('lat')
            instance.center = {'type': 'Point', 'coordinates': [lng, lat]}

        if 'dependent_id' in validated_data:
            dependent_id = validated_data.pop('dependent_id')
            dependent = User.objects(id=dependent_id).first()
            if not dependent:
                raise serializers.ValidationError(
                    {"dependent_id": "User with that ID not found."})
            instance.dependent_id = dependent

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        return instance.save()


class LinkChildSerializer(serializers.Serializer):
    dependent_email = serializers.EmailField()

    def validate_dependent_email(self, value):
        return value.lower()
