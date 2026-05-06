from django.urls import path
from rest_framework.response import Response
from rest_framework.views import APIView

# Temporary placeholder view to stop the 404 errors from the frontend spam
class PlaceholderNotificationView(APIView):
    def get(self, request):
        return Response({"message": "Notification system active", "notifications": []})

urlpatterns = [
    # This matches the 'notifications/' path from your main urls.py
    path('', PlaceholderNotificationView.as_view(), name='notification-list'),
]