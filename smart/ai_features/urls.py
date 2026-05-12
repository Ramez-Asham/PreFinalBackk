from django.urls import path
from .views.mock_views import MockDescribeImageView, MockReadTextView

urlpatterns = [
    # MOCK (for testing now)
    path('mock/describe/', MockDescribeImageView.as_view(), name='mock-describe'),
    path('mock/read/', MockReadTextView.as_view(), name='mock-read'),

    # REAL (when AI models are ready) — uncomment real_views.py first
    # path('describe/', DescribeImageView.as_view(), name='real-describe'),
    # path('read/', ReadTextView.as_view(), name='real-read'),
]
