from rest_framework import serializers
from .models import User
from django.contrib.auth.hashers import make_password


class UserSerializer(serializers.Serializer):
    """
    Standard DRF Serializer mapping to MongoEngine User document.
    """
    id = serializers.CharField(read_only=True)
    full_name = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=User.ROLE_CHOICES)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    created_at = serializers.DateTimeField(read_only=True)

    def create(self, validated_data):
        return User(**validated_data).save()

    def update(self, instance, validated_data):
        instance.full_name = validated_data.get(
            'full_name', instance.full_name)
        instance.email = validated_data.get('email', instance.email)
        instance.role = validated_data.get('role', instance.role)
        instance.phone_number = validated_data.get(
            'phone_number', instance.phone_number)
        instance.save()
        return instance


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    phone_number = serializers.CharField(required=False, allow_blank=True, default='')
    role = serializers.ChoiceField(
        choices=User.ROLE_CHOICES, default='visually_impaired')

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects(email=value).first():
            raise serializers.ValidationError("Email already exists.")
        return value

    def create(self, validated_data):
        validated_data['email'] = validated_data['email'].strip().lower()
        validated_data['password'] = make_password(validated_data['password'])
        try:
            user = User(**validated_data)
            user.save()
            print(f"[REGISTER OK] Saved user: {user.id} / {user.email}")
            return user
        except Exception as e:
            print(f"[REGISTER DB ERROR] {type(e).__name__}: {e}")
            raise


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
