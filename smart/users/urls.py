from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views.auth_views import FCMTokenView, RegisterView, LoginView, GoogleAuthView, MeParentsView, MeView
from .views.dashboard_views import DashboardStatsView

urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('auth/google/', GoogleAuthView.as_view(), name='google-auth'),
    path('fcm-token/', FCMTokenView.as_view(), name='fcm-token'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('me/', MeView.as_view(), name='me'),
    path('me/parents/', MeParentsView.as_view(), name='me-parents'),
    path('dashboard/stats/', DashboardStatsView.as_view(), name='dashboard-stats'),
]
