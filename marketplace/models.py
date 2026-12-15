
from django.db import models
from django.contrib.auth.models import User


class Category(models.Model):

    CATEGORY_TYPES = [
        ('produce', 'Farm Produce'),
        ('input', 'Agricultural Inputs'),
    ]

    name = models.CharField(max_length=100, unique=True)

    category_type = models.CharField(
        max_length=20,
        choices=CATEGORY_TYPES
    )

    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Product(models.Model):

    seller = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='products'
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='products'
    )

    name = models.CharField(max_length=200)

    description = models.TextField()

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    quantity = models.PositiveIntegerField(default=1)

    unit = models.CharField(
        max_length=50,
        default='kg'
    )

    image = models.ImageField(
        upload_to='products/',
        blank=True,
        null=True
    )

    is_available = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
