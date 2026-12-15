
from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'buyer',
        'total_amount',
        'status',
        'payment_status',
        'created_at',
    )
    list_filter = ('status', 'payment_status', 'created_at')
    search_fields = ('buyer__username', 'phone', 'full_name')
    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = (
        'product_name',
        'order',
        'seller',
        'quantity',
        'subtotal',
    )
