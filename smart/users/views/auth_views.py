from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.contrib.auth.hashers import check_password
from django.shortcuts import redirect
from django.conf import settings
from datetime import datetime, timedelta
import requests
import jwt

from users.models import User
from users.serializers import RegisterSerializer, LoginSerializer
from shared.tokens import get_tokens_for_user


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()

            # --- حفظ الـ FCM Token للإشعارات ---
            fcm_token = request.data.get('fcm_token')
            if isinstance(fcm_token, str) and fcm_token.strip():
                user.fcm_token = fcm_token.strip()
                user.save()
            # -----------------------------------

            tokens = get_tokens_for_user(user)
            # Resolve linked users' emails → User objects so frontend gets IDs
            parent_emails = getattr(user, 'linked_parents', [])
            parents = User.objects(email__in=parent_emails) if parent_emails else []
            dependent_emails = getattr(user, 'linked_dependents', [])
            dependents = User.objects(email__in=dependent_emails) if dependent_emails else []
            return Response({
                'message': 'User registered successfully.',
                'user': {
                    'id': str(user.id),
                    'full_name': user.full_name,
                    'email': user.email,
                    'role': user.role,
                    'linked_parents': [
                        {'id': str(p.id), 'full_name': p.full_name, 'email': p.email}
                        for p in parents
                    ],
                    'linked_dependents': [
                        {'id': str(d.id), 'full_name': d.full_name, 'email': d.email}
                        for d in dependents
                    ],
                },
                **tokens
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data['email'].strip().lower()
        password = serializer.validated_data['password']
        user = User.objects(email__iexact=email).first()


        is_valid_pwd = False
        if user:
            is_valid_pwd = check_password(password, user.password)

        # 1. رفض الدخول لو البيانات غلط
        if not user or not is_valid_pwd:
            return Response({'error': 'Invalid email or password.'}, status=status.HTTP_401_UNAUTHORIZED)

        # 2. --- حفظ الـ FCM Token للإشعارات ---
        fcm_token = request.data.get('fcm_token')
        if isinstance(fcm_token, str) and fcm_token.strip():
            user.fcm_token = fcm_token.strip()
            user.save()
        # ---------------------------------------

        tokens = get_tokens_for_user(user)

        # Resolve linked users' emails → User objects so frontend gets IDs
        parent_emails = getattr(user, 'linked_parents', [])
        parents = User.objects(email__in=parent_emails) if parent_emails else []
        dependent_emails = getattr(user, 'linked_dependents', [])
        dependents = User.objects(email__in=dependent_emails) if dependent_emails else []

        return Response({
            'message': 'Login successful.',
            'user': {
                'id': str(user.id),
                'full_name': user.full_name,
                'email': user.email,
                'role': user.role,
                'avatar': user.avatar,
                'linked_parents': [
                    {'id': str(p.id), 'full_name': p.full_name, 'email': p.email}
                    for p in parents
                ],
                'linked_dependents': [
                    {'id': str(d.id), 'full_name': d.full_name, 'email': d.email}
                    for d in dependents
                ],
            },
            **tokens
        })


class GoogleAuthView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        code = request.GET.get('code')
        if not code:
            return Response({'error': 'No code provided'}, status=400)

        token_res = requests.post('https://oauth2.googleapis.com/token', data={
            'code': code,
            'client_id': settings.GOOGLE_CLIENT_ID,
            'client_secret': settings.GOOGLE_CLIENT_SECRET,
            'redirect_uri': 'http://127.0.0.1:8000/users/auth/google/',
            'grant_type': 'authorization_code',
        })
        token_data = token_res.json()
        if 'error' in token_data:
            return Response({'error': token_data}, status=400)

        user_info_res = requests.get(
            'https://www.googleapis.com/oauth2/v2/userinfo',
            headers={'Authorization': f'Bearer {token_data["access_token"]}'}
        )
        user_info = user_info_res.json()

        user = User.objects(email=user_info['email']).first()
        if not user:
            user = User(
                email=user_info['email'],
                full_name=user_info.get('name', 'Google User'),
                password='',
                role='visually_impaired',
                google_id=user_info.get('id'),
                avatar=user_info.get('picture'),
            )
            user.save()
        else:
            user.google_id = user_info.get('id')
            user.avatar = user_info.get('picture')
            user.save()

        # --- حفظ الـ FCM Token للإشعارات ---
        fcm_token = request.GET.get('fcm_token')
        if isinstance(fcm_token, str) and fcm_token.strip():
            user.fcm_token = fcm_token.strip()
            user.save()
        # -----------------------------------

        payload = {
            'user_id': str(user.id),
            'email': user.email,
            'role': user.role,
            'exp': datetime.utcnow() + timedelta(days=1),
        }
        access_token = jwt.encode(
            payload, settings.SECRET_KEY, algorithm='HS256')
        return redirect(f'http://127.0.0.1:8000/users/auth/callback/?access={access_token}')


class FCMTokenView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        fcm_token = request.data.get('fcm_token')
        if not fcm_token or not isinstance(fcm_token, str):
            return Response(
                {'error': 'fcm_token is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        fcm_token = fcm_token.strip()
        if not fcm_token:
            return Response(
                {'error': 'fcm_token cannot be empty.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        request.user.fcm_token = fcm_token
        request.user.save()
        return Response({'message': 'FCM token saved.'}, status=status.HTTP_200_OK)


class MeParentsView(APIView):
    """GET /users/me/parents/ — returns all linked parents for the logged-in child."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        parent_emails = getattr(request.user, 'linked_parents', [])
        if not parent_emails:
            return Response(
                {'linked_parents': [], 'message': 'No users linked to this account.'},
                status=status.HTTP_200_OK
            )
        parents = User.objects(email__in=parent_emails)
        return Response({
            'linked_parents': [
                {'id': str(p.id), 'full_name': p.full_name, 'email': p.email}
                for p in parents
            ]
        }, status=status.HTTP_200_OK)


class MeView(APIView):
    """GET /api/users/me/ - Returns comprehensive user info"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # Resolve linked parents
        parent_emails = getattr(user, 'linked_parents', [])
        parents = User.objects(email__in=parent_emails) if parent_emails else []

        # Resolve linked dependents
        dependent_emails = getattr(user, 'linked_dependents', [])
        dependents = User.objects(email__in=dependent_emails) if dependent_emails else []

        # Resolve emergency contacts
        emergency_contact_emails = getattr(user, 'emergency_contacts', [])

        return Response({
            "id": str(user.id),
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "avatar": user.avatar,
            "is_active": getattr(user, 'is_active', True),
            "phone_number": getattr(user, 'phone_number', None),
            "linked_parents": [
                {
                    'id': str(p.id),
                    'full_name': p.full_name,
                    'email': p.email,
                    'avatar': p.avatar
                }
                for p in parents
            ],
            "linked_dependents": [
                {
                    'id': str(d.id),
                    'full_name': d.full_name,
                    'email': d.email,
                    'avatar': d.avatar
                }
                for d in dependents
            ],
            "emergency_contacts": [
                {'email': email}
                for email in emergency_contact_emails
            ],
            "created_at": user.created_at.isoformat() if getattr(user, 'created_at', None) else None,
        }, status=status.HTTP_200_OK)
