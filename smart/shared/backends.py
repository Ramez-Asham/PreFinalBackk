from django.contrib.auth.hashers import check_password
from users.models import User


class MongoAuthBackend:
    def authenticate(self, request, email=None, password=None, **kwargs):
        try:
            user = User.objects.get(email=email)
            if check_password(password, user.password):
                return user
        except Exception:
            return None

    def get_user(self, user_id):
        try:
            return User.objects.get(id=user_id)
        except Exception:
            return None
