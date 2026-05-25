from django.urls import path
from .views.alert_views import (
    AnswerCallView,
    CallHistoryView,
    EndCallView,
    EmergencyAlertView,
    EmergencyHistoryView,
    InitiateCallView,
    MarkNotificationsSeenView,
    NotificationsView,
    ResolveIncidentView,
)
from .views.simulation_views import SimulateLocationView

urlpatterns = [
    path('', EmergencyAlertView.as_view(), name='emergency-alert'),
    path('history/', EmergencyHistoryView.as_view(), name='emergency-history'),
    path('<str:incident_id>/resolve/', ResolveIncidentView.as_view(), name='resolve-incident'),
    path('simulate-location/', SimulateLocationView.as_view(), name='simulate-location'),
    path('initiate-call/', InitiateCallView.as_view(), name='initiate_call'),
    path('calls/history/', CallHistoryView.as_view(), name='call-history'),
    path('calls/<str:call_id>/answer/', AnswerCallView.as_view(), name='answer-call'),
    path('calls/<str:call_id>/end/', EndCallView.as_view(), name='end-call'),
    path('notifications/', NotificationsView.as_view(), name='notifications'),
    path('notifications/mark-seen/', MarkNotificationsSeenView.as_view(), name='notifications-mark-seen'),

]
