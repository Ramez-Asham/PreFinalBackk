from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views.auth_views import FCMTokenView, RegisterView, LoginView, GoogleAuthView, MeParentsView, MeView
from .views.dashboard_views import DashboardStatsView
from .views.voice_auth_views import process_voice_login, process_voice_text
from locations.views.safezone_views import LinkUserView

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('auth/google/', GoogleAuthView.as_view(), name='google-auth'),
    path('fcm-token/', FCMTokenView.as_view(), name='fcm-token'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('me/', MeView.as_view(), name='me'),
    path('me/parents/', MeParentsView.as_view(), name='me-parents'),
    path('me/linked/', MeParentsView.as_view(), name='me-linked'),
    path('link/', LinkUserView.as_view(), name='link-user'),
    path('dashboard/stats/', DashboardStatsView.as_view(), name='dashboard-stats'),
    path('auth/voice-login/', process_voice_login, name='voice-login'),
    path('auth/voice-process/', process_voice_text, name='voice-process'),
    path('auth/voice-text/', process_voice_text, name='voice-text'),
]
