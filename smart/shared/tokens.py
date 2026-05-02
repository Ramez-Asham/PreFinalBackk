from rest_framework_simplejwt.tokens import RefreshToken

def get_tokens_for_user(user):
    class TokenUser:
        def __init__(self, u):
            self.pk       = str(u.id)
            self.id       = str(u.id)
            self.is_active = u.is_active

        @property
        def is_anonymous(self):
            return False

    refresh = RefreshToken.for_user(TokenUser(user))
    refresh['email'] = user.email
    refresh['role']  = user.role
    refresh['name']  = getattr(user, 'full_name', '')

    return {
        'refresh': str(refresh),
        'access':  str(refresh.access_token),
    }
