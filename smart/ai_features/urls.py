from django.urls import path
# from .views.mock_views import MockDescribeImageView, MockReadTextView


from .views.real_views import AskImageView, CardsView, CommunicateView, DescribeImageView, MoneyView, NearestObjectView, ProductsView, ReadTextView

urlpatterns = [
    path('describe/', DescribeImageView.as_view(), name='describe_image'),
    path('read/', ReadTextView.as_view(), name='read_text'),
    path('ask/', AskImageView.as_view(), name='ask_image'),
    path('communicate/', CommunicateView.as_view(), name='communicate'),
    path('nearest/', NearestObjectView.as_view(), name='nearest'),
    path('cards/', CardsView.as_view(), name='cards'),
    path('products/', ProductsView.as_view(), name='products'),
    path('money/', MoneyView.as_view(), name='money'),
]

