from django.urls import path
# from .views.mock_views import MockDescribeImageView, MockReadTextView


from .views.real_views import DescribeImageView, ReadTextView

urlpatterns = [
    path('describe/', DescribeImageView.as_view(), name='describe_image'),
    path('read/', ReadTextView.as_view(), name='read_text'),
]

