from django.urls import path
from .views.alert_views import (
    EmergencyAlertView,
    EmergencyHistoryView,
    ResolveIncidentView,
)
from .views.simulation_views import SimulateLocationView

urlpatterns = [
    path('', EmergencyAlertView.as_view(), name='emergency-alert'),
    path('history/', EmergencyHistoryView.as_view(), name='emergency-history'),
    path('<str:incident_id>/resolve/', ResolveIncidentView.as_view(), name='resolve-incident'),
    path('simulate-location/', SimulateLocationView.as_view(), name='simulate-location'),
]
