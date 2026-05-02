from django.urls import path
from .views.alert_views import EmergencyAlertView, EmergencyHistoryView
from .views.simulation_views import SimulateLocationView

urlpatterns = [
    path('', EmergencyAlertView.as_view(), name='emergency-alert'),
    path('history/', EmergencyHistoryView.as_view(), name='emergency-history'),
    path('simulate-location/', SimulateLocationView.as_view(),
         name='simulate-location'),
]
