
from django.urls import path
from . import views

urlpatterns = [
    path('cart/', views.cart, name='cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:product_id>/', views.update_cart, name='update_cart'),
    path('cart/remove/<int:product_id>/', views.remove_from_cart, name='remove_from_cart'),

    path('checkout/', views.checkout, name='checkout'),
    path('my-orders/', views.order_history, name='order_history'),

    path(
        'payment-pending/<int:order_id>/',
        views.payment_pending,
        name='payment_pending'
    ),

    path(
        'success/<int:order_id>/',
        views.order_success,
        name='order_success'
    ),
    path(
    'mpesa/callback/',
    views.mpesa_callback,
    name='mpesa_callback'
),
path('seller-orders/', views.seller_orders, name='seller_orders'),

path(
    'seller-orders/update/<int:item_id>/',
    views.update_fulfillment_status,
    name='update_fulfillment_status'
),

path(
    'payment-check/<int:order_id>/',
    views.check_payment_status,
    name='check_payment_status'
),
]
