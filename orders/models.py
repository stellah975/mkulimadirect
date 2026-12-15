
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from marketplace.models import Product


class Order(models.Model):

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('unpaid', 'Unpaid'),
        ('pending', 'Payment Pending'),
        ('paid', 'Paid'),
        ('failed', 'Failed'),
    ]

    buyer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='orders'
    )

    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    delivery_location = models.CharField(max_length=255)
    notes = models.TextField(blank=True)

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default='unpaid'
    )

    payment_method = models.CharField(
        max_length=30,
        default='mpesa'
    )

    payment_phone = models.CharField(
        max_length=20,
        blank=True
    )

    mpesa_checkout_request_id = models.CharField(
        max_length=100,
        blank=True
    )

    mpesa_merchant_request_id = models.CharField(
        max_length=100,
        blank=True
    )

    mpesa_receipt_number = models.CharField(
        max_length=50,
        blank=True
    )

    mpesa_result_code = models.IntegerField(
        null=True,
        blank=True
    )

    mpesa_result_description = models.TextField(
        blank=True
    )

    payment_requested_at = models.DateTimeField(
        null=True,
        blank=True
    )

    paid_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.id} - {self.buyer.username}"

    def mark_as_paid(self, receipt_number):
        self.payment_status = 'paid'
        self.mpesa_receipt_number = receipt_number
        self.paid_at = timezone.now()
        self.save(
            update_fields=[
                'payment_status',
                'mpesa_receipt_number',
                'paid_at',
            ]
        )


class OrderItem(models.Model):

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT
    )

    seller = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='sold_order_items'
    )

    product_name = models.CharField(max_length=200)

    quantity = models.PositiveIntegerField()

    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"
    
    FULFILLMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
    ]

    fulfillment_status = models.CharField(
        max_length=20,
        choices=FULFILLMENT_STATUS_CHOICES,
        default='pending'
    )

