from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed
from django.utils.translation import gettext_lazy as _
from users.models import User


class MongoJWTAuthentication(JWTAuthentication):
    """
    Custom JWT Authentication class for Django REST Framework that 
    retrieves the User from MongoEngine instead of Django's SQL auth.User.
    """

    def get_user(self, validated_token):
        """
        Attempts to find and return a user using the given validated token.
        """
        try:
            user_id = validated_token['user_id']
        except KeyError:
            raise AuthenticationFailed(
                _('Token contained no recognizable user identification'))

        user = User.objects(id=user_id).first()

        if not user:
            raise AuthenticationFailed(
                _('User not found'), code='user_not_found')

        if not user.is_active:
            raise AuthenticationFailed(
                _('User is inactive'), code='user_inactive')

        return user
