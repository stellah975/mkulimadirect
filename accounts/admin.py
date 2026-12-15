
from django.contrib import admin
from .models import AccountProfile


@admin.register(AccountProfile)
class AccountProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'role',
        'phone',
        'location',
        'seller_status',
        'created_at',
    )

    list_filter = ('role', 'seller_status')

    search_fields = (
        'user__username',
        'user__email',
        'phone',
        'location',
    )

    list_editable = ('seller_status',)
