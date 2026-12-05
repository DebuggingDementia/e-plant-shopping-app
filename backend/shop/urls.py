from django.urls import path
from . import views

urlpatterns = [
    path('auth/session/', views.session_view),
    path('auth/register/', views.register_view),
    path('auth/login/', views.login_view),
    path('auth/logout/', views.logout_view),
    path('auth/profile/', views.profile_view),
    path('auth/password/change/', views.password_change_view),
    path('auth/password/reset/', views.reset_request_view),
    path('auth/password/reset/confirm/', views.reset_confirm_view),
    path('auth/email/verify/resend/', views.verification_resend_view),
    path('auth/email/verify/confirm/', views.verification_confirm_view),
    path('auth/email/change/', views.email_change_view),
    path('auth/email/change/confirm/', views.email_change_confirm_view),
    path('categories/', views.categories_view),
    path('products/', views.products_view),
    path('products/<slug:slug>/', views.product_view),
    path('cart/', views.cart_view),
    path('cart/merge/', views.cart_merge_view),
    path('cart/items/<slug:product_id>/', views.cart_item_view),
    path('checkout/quote/', views.checkout_quote_view),
    path('checkout/', views.checkout_view),
    path('addresses/', views.addresses_view),
    path('addresses/<int:address_id>/', views.address_view),
    path('orders/', views.orders_view),
    path('orders/<uuid:order_id>/', views.order_view),
]
