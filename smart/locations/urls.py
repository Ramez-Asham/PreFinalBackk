from django.urls import path
from .views.tracking_views import LocationUpdateView, LocationRetrieveView
from .views.safezone_views import SafeZoneView, LinkUserView, LinkedUsersView

urlpatterns = [
    path('location/update/', LocationUpdateView.as_view(), name='location-update'),
    path('location/child/<str:child_id>/',
         LocationRetrieveView.as_view(), name='location-retrieve'),
    path('safezone/', SafeZoneView.as_view(), name='safezone'),
    path('safezone/<str:zone_id>/', SafeZoneView.as_view(), name='safezone-delete'),
    path('linked-users/', LinkedUsersView.as_view(), name='linked-users'),
    path('link-user/', LinkUserView.as_view(), name='link-user'),
    path('linked-children/', LinkedUsersView.as_view(), name='linked-children'),
    path('link-child/', LinkUserView.as_view(), name='link-child'),
]
