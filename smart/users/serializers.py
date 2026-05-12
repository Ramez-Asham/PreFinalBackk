from rest_framework import serializers
from .models import User
from django.contrib.auth.hashers import make_password

class UserSerializer(serializers.Serializer):
    """
    Serializer يعرض بيانات المستخدم (Mapping من MongoEngine Document)
    """
    # نستخدم str لضمان تحويل ObjectId الخاص بـ MongoDB إلى نص
    id = serializers.CharField(read_only=True) 
    full_name = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=User.ROLE_CHOICES)
    phone_number = serializers.CharField(required=False, allow_blank=True)
    created_at = serializers.DateTimeField(read_only=True)

    def create(self, validated_data):
        return User(**validated_data).save()

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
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
            raise serializers.ValidationError("هذا البريد الإلكتروني مسجل بالفعل.")
        return value

    def create(self, validated_data):
        validated_data['email'] = validated_data['email'].strip().lower()
        validated_data['password'] = make_password(validated_data['password'])
        
        try:
            user = User(**validated_data)
            user.save()
            return user
        except Exception as e:
            raise serializers.ValidationError({"db_error": str(e)})

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)