
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from accounts.models import AccountProfile
from django.db.models import Q
from .models import Product, Category
from .forms import ProductForm


def approved_seller_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):

        if request.user.is_staff:
            raise PermissionDenied

        try:
            profile = request.user.profile
        except AccountProfile.DoesNotExist:
            raise PermissionDenied

        if profile.role != 'seller':
            raise PermissionDenied

        if profile.seller_status != 'approved':
            raise PermissionDenied

        return view_func(request, *args, **kwargs)

    return wrapper


@approved_seller_required
def add_product(request):

    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)

        if form.is_valid():
            product = form.save(commit=False)
            product.seller = request.user
            product.save()

            messages.success(
                request,
                'Your product has been added successfully!'
            )

            return redirect('my_products')

    else:
        form = ProductForm()

    return render(request, 'marketplace/add_product.html', {
        'form': form
    })


@approved_seller_required
def my_products(request):

    products = Product.objects.filter(
        seller=request.user
    ).order_by('-created_at')

    return render(request, 'marketplace/my_products.html', {
        'products': products
    })


@approved_seller_required
def edit_product(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id,
        seller=request.user
    )

    if request.method == 'POST':
        form = ProductForm(
            request.POST,
            request.FILES,
            instance=product
        )

        if form.is_valid():
            form.save()
            messages.success(request, 'Product updated successfully!')
            return redirect('my_products')

    else:
        form = ProductForm(instance=product)

    return render(request, 'marketplace/add_product.html', {
        'form': form,
        'editing': True
    })


@approved_seller_required
def delete_product(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id,
        seller=request.user
    )

    if request.method == 'POST':
        product.delete()
        messages.success(request, 'Product deleted successfully!')

    return redirect('my_products')

def product_list(request):
    products = Product.objects.filter(
        is_available=True,
        quantity__gt=0
    ).select_related('category', 'seller').order_by('-created_at')

    categories = Category.objects.all().order_by('name')

    search_query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(category__name__icontains=search_query)
        )

    if category_id.isdigit():
        products = products.filter(category_id=int(category_id))

    return render(request, 'marketplace/product_list.html', {
        'products': products,
        'categories': categories,
        'search_query': search_query,
      'selected_category': int(category_id) if category_id.isdigit() else None,
    })


def product_detail(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id,
        is_available=True,
        quantity__gt=0
    )

    return render(request, 'marketplace/product_detail.html', {
        'product': product
    })
