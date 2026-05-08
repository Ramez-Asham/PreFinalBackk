from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('users/', include('users.urls')),
    path('locations/', include('locations.urls')),
    path('emergency/', include('emergency.urls')),
    path('ai/', include('ai_features.urls')),
    path('notifications/', include('shared.urls')), # Django crashes if 'shared/urls.py' is missing
]