from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # Keep only if Django still needs to serve WebSocket to other clients
    # (e.g., parent dashboard). The mobile app now connects directly to
    # the FastAPI AI service for both WebRTC video and alert WebSockets.
]
