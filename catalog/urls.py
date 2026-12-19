from django.urls import path

from . import views

app_name = 'catalog'

urlpatterns = [
    # Pages
    path('', views.HomeView.as_view(), name='home'),
    path('products/', views.ProductListView.as_view(), name='product_list'),
    path('products/<slug:slug>/', views.ProductDetailView.as_view(), name='product_detail'),
    path('products/<slug:slug>/price-history/', views.PriceHistoryView.as_view(), name='price_history'),

    # Comparison
    path('compare/', views.ProductComparisonView.as_view(), name='compare'),
    path('compare/add/<int:product_id>/', views.add_to_compare, name='add_to_compare'),
    path('compare/remove/<int:product_id>/', views.remove_from_compare, name='remove_from_compare'),
    path('compare/clear/', views.clear_compare, name='clear_compare'),

    # Reviews
    path('products/<slug:slug>/review/', views.ReviewCreateView.as_view(), name='submit_review'),
    path('reviews/<int:review_id>/delete/', views.delete_review, name='delete_review'),

    # Wishlist
    path('wishlist/', views.WishlistView.as_view(), name='wishlist'),
    path('wishlist/toggle/<int:product_id>/', views.toggle_wishlist, name='toggle_wishlist'),

    # Price Alerts
    path('price-alerts/', views.PriceAlertListView.as_view(), name='price_alerts'),
    path('price-alerts/create/', views.create_price_alert_from_list, name='create_price_alert_from_list'),
    path('price-alerts/<int:alert_id>/edit/', views.edit_price_alert, name='edit_price_alert'),
    path('products/<slug:slug>/price-alert/', views.PriceAlertCreateView.as_view(), name='create_price_alert'),
    path('price-alerts/<int:alert_id>/delete/', views.delete_price_alert, name='delete_price_alert'),

    # Authentication
    path('accounts/register/', views.RegisterView.as_view(), name='register'),
    path('accounts/login/', views.CustomLoginView.as_view(), name='login'),
    path('accounts/logout/', views.CustomLogoutView.as_view(), name='logout'),

    # REST API
    path('api/products/', views.ProductListAPIView.as_view(), name='api_product_list'),
    path('api/products/<slug:slug>/', views.ProductDetailAPIView.as_view(), name='api_product_detail'),
    path('api/products/<slug:slug>/reviews/', views.ProductReviewListAPIView.as_view(), name='api_product_reviews'),
    path('api/categories/', views.CategoryListAPIView.as_view(), name='api_category_list'),
    path('api/brands/', views.BrandListAPIView.as_view(), name='api_brand_list'),
    path('api/compare/', views.CompareAPIView.as_view(), name='api_compare'),
]
