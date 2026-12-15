from django.utils import timezone
from decimal import Decimal

import requests

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404

from accounts.models import AccountProfile
from marketplace.models import Product
from .models import Order, OrderItem
from .mpesa import (
    initiate_stk_push,
    normalize_phone_number,
    query_stk_push,
)

import json
import logging

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)


def get_cart_items(request):
    cart_data = request.session.get('cart', {})
    product_ids = [
        int(pid) for pid in cart_data
        if str(pid).isdigit()
    ]

    products = Product.objects.filter(
        id__in=product_ids,
        is_available=True
    ).select_related('category', 'seller')

    items = []
    total = Decimal('0.00')

    for product in products:
        quantity = int(cart_data.get(str(product.id), 0))

        if quantity <= 0:
            continue

        subtotal = product.price * quantity
        total += subtotal

        items.append({
            'product': product,
            'quantity': quantity,
            'subtotal': subtotal,
        })

    return items, total


def add_to_cart(request, product_id):
    if request.method != 'POST':
        return redirect('product_list')

    product = get_object_or_404(
        Product,
        id=product_id,
        is_available=True,
        quantity__gt=0
    )

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        messages.error(request, 'Invalid quantity.')
        return redirect('product_detail', product_id=product.id)

    cart_data = request.session.get('cart', {})
    current_quantity = int(cart_data.get(str(product.id), 0))

    if quantity < 1 or current_quantity + quantity > product.quantity:
        messages.error(request, 'Requested quantity is not available.')
        return redirect('product_detail', product_id=product.id)

    cart_data[str(product.id)] = current_quantity + quantity
    request.session['cart'] = cart_data
    request.session.modified = True

    messages.success(request, f'{product.name} added to your cart.')
    return redirect('cart')


def cart(request):
    items, total = get_cart_items(request)

    return render(request, 'orders/cart.html', {
        'items': items,
        'total': total,
    })


def update_cart(request, product_id):
    if request.method != 'POST':
        return redirect('cart')

    cart_data = request.session.get('cart', {})
    product = get_object_or_404(Product, id=product_id)

    try:
        quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        messages.error(request, 'Invalid quantity.')
        return redirect('cart')

    if quantity < 1:
        cart_data.pop(str(product_id), None)
    elif quantity > product.quantity:
        messages.error(request, 'Quantity exceeds available stock.')
        return redirect('cart')
    else:
        cart_data[str(product_id)] = quantity

    request.session['cart'] = cart_data
    request.session.modified = True

    return redirect('cart')


def remove_from_cart(request, product_id):
    if request.method == 'POST':
        cart_data = request.session.get('cart', {})
        cart_data.pop(str(product_id), None)

        request.session['cart'] = cart_data
        request.session.modified = True

    return redirect('cart')


@login_required
def checkout(request):
    if request.user.is_staff:
        messages.error(request, 'Admin accounts cannot place orders.')
        return redirect('product_list')

    try:
        profile = request.user.profile
    except AccountProfile.DoesNotExist:
        messages.error(request, 'Please complete your account profile.')
        return redirect('product_list')

    if profile.role != 'buyer':
        messages.error(request, 'Only buyer accounts can place orders.')
        return redirect('product_list')

    items, total = get_cart_items(request)

    if not items:
        messages.warning(request, 'Your shopping cart is empty.')
        return redirect('cart')

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        phone_input = request.POST.get('phone', '').strip()
        location = request.POST.get('delivery_location', '').strip()
        notes = request.POST.get('notes', '').strip()

        if not full_name or not phone_input or not location:
            messages.error(
                request,
                'Please complete all required delivery details.'
            )
            return render(request, 'orders/checkout.html', {
                'items': items,
                'total': total,
            })

        try:
            payment_phone = normalize_phone_number(phone_input)
        except ValueError as error:
            messages.error(request, str(error))
            return render(request, 'orders/checkout.html', {
                'items': items,
                'total': total,
            })

        order = None

        try:
            with transaction.atomic():
                cart_data = request.session.get('cart', {})
                locked_items = []
                calculated_total = Decimal('0.00')

                for item in items:
                    product = Product.objects.select_for_update().get(
                        id=item['product'].id
                    )

                    quantity = int(cart_data.get(str(product.id), 0))

                    if (
                        quantity < 1
                        or not product.is_available
                        or product.quantity < quantity
                    ):
                        raise ValidationError(
                            f'Insufficient stock for {product.name}. '
                            'Please update your cart.'
                        )

                    subtotal = product.price * quantity
                    calculated_total += subtotal

                    locked_items.append({
                        'product': product,
                        'quantity': quantity,
                        'subtotal': subtotal,
                    })

                # Daraja STK Push accepts whole-number KSh amounts.
                if calculated_total != calculated_total.to_integral_value():
                    raise ValidationError(
                        'Your order total must be a whole KSh amount '
                        'for this M-Pesa checkout. Please adjust product '
                        'quantities or prices.'
                    )

                order = Order.objects.create(
                    buyer=request.user,
                    full_name=full_name,
                    phone=phone_input,
                    payment_phone=payment_phone,
                    delivery_location=location,
                    notes=notes,
                    total_amount=calculated_total,
                    payment_method='mpesa',
                    payment_status='unpaid',
                )

                for item in locked_items:
                    product = item['product']
                    quantity = item['quantity']

                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        seller=product.seller,
                        product_name=product.name,
                        quantity=quantity,
                        unit_price=product.price,
                        subtotal=item['subtotal'],
                    )

        except (ValidationError, Product.DoesNotExist) as error:
            messages.error(request, str(error))
            return redirect('cart')

        # The order is saved before contacting Safaricom.
        # This means we have an order ID to use as the account reference.
        try:
            response_data = initiate_stk_push(
                phone=payment_phone,
                amount=order.total_amount,
                order_id=order.id,
            )

            checkout_request_id = response_data.get('CheckoutRequestID')
            merchant_request_id = response_data.get('MerchantRequestID')
            response_code = response_data.get('ResponseCode')

            if response_code != '0' or not checkout_request_id:
                raise ValueError(
                    response_data.get(
                        'ResponseDescription',
                        'Safaricom did not accept the payment request.'
                    )
                )

            order.mpesa_checkout_request_id = checkout_request_id
            order.mpesa_merchant_request_id = merchant_request_id or ''
            order.payment_status = 'pending'
            order.payment_requested_at = timezone.now()

            order.save(update_fields=[
                'mpesa_checkout_request_id',
                'mpesa_merchant_request_id',
                'payment_status',
                'payment_requested_at',
            ])
            request.session['cart'] = {}
            request.session.modified = True

            return redirect('payment_pending', order_id=order.id)

        except (requests.RequestException, ValueError, KeyError) as error:
            order.payment_status = 'failed'
            order.mpesa_result_description = (
                'Could not initiate M-Pesa payment. '
                'Please try again or contact the administrator.'
            )
            order.save(update_fields=[
                'payment_status',
                'mpesa_result_description',
            ])

            messages.error(
                request,
                'The order was created, but the M-Pesa request could not '
                'be started. Please contact the administrator.'
            )

            # Do not expose technical API errors or credentials to buyers.
            return redirect('order_success', order_id=order.id)

    return render(request, 'orders/checkout.html', {
        'items': items,
        'total': total,
    })


@login_required
def payment_pending(request, order_id):
    order = get_object_or_404(
        Order,
        id=order_id,
        buyer=request.user
    )

    return render(request, 'orders/payment_pending.html', {
        'order': order,
    })


@login_required
def order_success(request, order_id):
    order = get_object_or_404(
        Order,
        id=order_id,
        buyer=request.user
    )

    return render(request, 'orders/order_success.html', {
        'order': order,
    })

@csrf_exempt
@require_POST
def mpesa_callback(request):
    """
    Receive and process Safaricom STK Push payment callbacks.
    """

    try:
        payload = json.loads(request.body.decode('utf-8'))
        callback = payload['Body']['stkCallback']

        checkout_request_id = callback.get('CheckoutRequestID')
        merchant_request_id = callback.get('MerchantRequestID')
        result_code = int(callback.get('ResultCode'))

        if not checkout_request_id:
            logger.warning('M-Pesa callback missing CheckoutRequestID.')
            return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Accepted'})

    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        logger.warning('Invalid M-Pesa callback received.')
        return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Accepted'})

    with transaction.atomic():

        order = Order.objects.select_for_update().filter(
            mpesa_checkout_request_id=checkout_request_id
        ).first()

        if order is None:
            logger.warning(
                'M-Pesa callback received for unknown checkout request: %s',
                checkout_request_id
            )
            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Accepted'
            })

        # Do not allow an already-paid order to be processed again.
        if order.payment_status == 'paid':
            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Already processed'
            })

        # Check that the merchant request ID matches the saved request.
        if (
            order.mpesa_merchant_request_id
            and merchant_request_id != order.mpesa_merchant_request_id
        ):
            logger.warning(
                'Merchant request ID mismatch for order %s',
                order.id
            )
            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Accepted'
            })

        # Save the result received from Safaricom.
        order.mpesa_result_code = result_code
        order.mpesa_result_description = callback.get('ResultDesc', '')

        # Failed, cancelled or timed-out payment.
        if result_code != 0:
            order.payment_status = 'failed'
            order.save(update_fields=[
                'mpesa_result_code',
                'mpesa_result_description',
                'payment_status',
            ])

            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Accepted'
            })

        # Extract successful payment metadata.
        metadata_items = (
            callback.get('CallbackMetadata', {}).get('Item', [])
        )

        metadata = {
            item.get('Name'): item.get('Value')
            for item in metadata_items
            if isinstance(item, dict) and item.get('Name')
        }

        receipt = metadata.get('MpesaReceiptNumber')
        amount = metadata.get('Amount')
        callback_phone = metadata.get('PhoneNumber')

        # Do not mark paid if essential payment information is missing.
        if not receipt or amount is None or callback_phone is None:
            order.mpesa_result_description = (
                'Payment callback is missing required payment details. '
                'Manual verification is required.'
            )
            order.save(update_fields=[
                'mpesa_result_code',
                'mpesa_result_description',
            ])

            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Accepted'
            })

        try:
            received_amount = Decimal(str(amount))
            received_phone = normalize_phone_number(callback_phone)
            expected_phone = normalize_phone_number(order.payment_phone)
        except (ValueError, TypeError):
            logger.warning(
                'Invalid payment metadata for order %s',
                order.id
            )
            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Accepted'
            })

        # Verify amount and phone against the saved order.
        if received_amount != order.total_amount:
            order.mpesa_result_description = (
                'Payment amount does not match the order total. '
                'Manual verification required.'
            )
            order.save(update_fields=[
                'mpesa_result_code',
                'mpesa_result_description',
            ])

            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Accepted'
            })

        if received_phone != expected_phone:
            order.mpesa_result_description = (
                'Payment phone number does not match the checkout number. '
                'Manual verification required.'
            )
            order.save(update_fields=[
                'mpesa_result_code',
                'mpesa_result_description',
            ])

            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Accepted'
            })

        # Lock all products and check stock before deducting anything.
        order_items = list(
            order.items.select_related('product').all()
        )

        products = {}

        for item in order_items:
            product = Product.objects.select_for_update().filter(
                id=item.product_id
            ).first()

            if (
                product is None
                or not product.is_available
                or product.quantity < item.quantity
            ):
                products = None
                break

            products[product.id] = product

        # A successful payment must still be recorded even if stock
        # needs manual resolution.
        if products is None:
            order.payment_status = 'paid'
            order.mpesa_receipt_number = str(receipt)
            order.paid_at = timezone.now()
            order.mpesa_result_description = (
                'Payment received, but stock is insufficient. '
                'Administrator must resolve fulfilment.'
            )
            order.save(update_fields=[
                'payment_status',
                'mpesa_receipt_number',
                'paid_at',
                'mpesa_result_code',
                'mpesa_result_description',
            ])

            logger.error(
                'Paid order %s has insufficient stock.',
                order.id
            )

            return JsonResponse({
                'ResultCode': 0,
                'ResultDesc': 'Accepted'
            })

        # Deduct stock exactly once.
        for item in order_items:
            product = products[item.product_id]
            product.quantity -= item.quantity

            if product.quantity == 0:
                product.is_available = False

            product.save(update_fields=[
                'quantity',
                'is_available',
            ])

        # Confirm payment.
        order.payment_status = 'paid'
        order.status = 'confirmed'
        order.mpesa_receipt_number = str(receipt)
        order.paid_at = timezone.now()

        order.save(update_fields=[
            'payment_status',
            'status',
            'mpesa_receipt_number',
            'paid_at',
            'mpesa_result_code',
            'mpesa_result_description',
        ])

        logger.info('Order %s successfully paid.', order.id)

    return JsonResponse({
        'ResultCode': 0,
        'ResultDesc': 'Accepted'
    })

@login_required
def check_payment_status(request, order_id):
    if request.method != 'POST':
        return redirect('payment_pending', order_id=order_id)

    order = get_object_or_404(
        Order,
        id=order_id,
        buyer=request.user
    )

    if order.payment_status == 'paid':
        messages.success(request, 'Your payment has been confirmed.')
        return redirect('order_success', order_id=order.id)

    if not order.mpesa_checkout_request_id:
        messages.error(request, 'No M-Pesa request is available for this order.')
        return redirect('order_success', order_id=order.id)

    try:
        result = query_stk_push(order.mpesa_checkout_request_id)

        result_code = result.get('ResultCode')

        if result_code is not None:
            result_code = int(result_code)

            with transaction.atomic():
                locked_order = Order.objects.select_for_update().get(
                    id=order.id
                )

                if locked_order.payment_status != 'paid':
                    locked_order.mpesa_result_code = result_code
                    locked_order.mpesa_result_description = result.get(
                        'ResultDesc', ''
                    )

                    if result_code != 0:
                        locked_order.payment_status = 'failed'
                    # ResultCode 0 confirms Safaricom processed the
                    # request, but callback metadata is still required
                    # before we mark the order paid.

                    locked_order.save(update_fields=[
                        'mpesa_result_code',
                        'mpesa_result_description',
                        'payment_status',
                    ])

        messages.info(
            request,
            'Safaricom status checked. A successful query alone does '
            'not complete payment confirmation. The payment callback '
            'must provide the transaction details.'
        )

    except (requests.RequestException, ValueError, KeyError) as error:
        logger.warning(
            'STK Query failed for order %s: %s',
            order.id,
            str(error)
        )
        messages.warning(
            request,
            'We could not check the payment right now. Please try again.'
        )

    return redirect('payment_pending', order_id=order.id)

@login_required
def order_history(request):
    if request.user.is_staff:
        messages.error(request, 'This page is for buyers only.')
        return redirect('product_list')

    try:
        profile = request.user.profile
    except AccountProfile.DoesNotExist:
        messages.error(request, 'Please complete your account profile.')
        return redirect('product_list')

    if profile.role != 'buyer':
        messages.error(request, 'Only buyers can view their order history.')
        return redirect('product_list')

    orders = Order.objects.filter(
        buyer=request.user
    ).order_by('-created_at')

    return render(request, 'orders/order_history.html', {
        'orders': orders,
    })

@login_required
def seller_orders(request):
    if request.user.is_staff:
        messages.error(request, 'Admin accounts cannot use the seller order page.')
        return redirect('product_list')

    try:
        profile = request.user.profile
    except AccountProfile.DoesNotExist:
        messages.error(request, 'Please complete your account profile.')
        return redirect('product_list')

    if profile.role != 'seller':
        messages.error(request, 'This page is for sellers only.')
        return redirect('product_list')

    if profile.seller_status != 'approved':
        messages.warning(request, 'Your seller account must be approved first.')
        return redirect('seller_dashboard')

    items = OrderItem.objects.filter(
        seller=request.user
    ).select_related(
        'order', 'product', 'order__buyer'
    ).order_by('-order__created_at')

    return render(request, 'orders/seller_orders.html', {
        'items': items,
    })


@login_required
def update_fulfillment_status(request, item_id):
    if request.method != 'POST':
        return redirect('seller_orders')

    if request.user.is_staff:
        messages.error(request, 'Admin accounts cannot use this seller action.')
        return redirect('product_list')

    try:
        profile = request.user.profile
    except AccountProfile.DoesNotExist:
        messages.error(request, 'Please complete your account profile.')
        return redirect('product_list')

    if profile.role != 'seller' or profile.seller_status != 'approved':
        messages.error(request, 'Only approved sellers can update fulfilment.')
        return redirect('product_list')

    item = get_object_or_404(
        OrderItem,
        id=item_id,
        seller=request.user
    )

    if item.order.payment_status != 'paid':
        messages.error(request, 'You can only process orders with confirmed payment.')
        return redirect('seller_orders')

    new_status = request.POST.get('fulfillment_status', '')
    allowed_statuses = {'processing', 'shipped', 'delivered'}

    if new_status not in allowed_statuses:
        messages.error(request, 'Invalid fulfilment status.')
        return redirect('seller_orders')

    item.fulfillment_status = new_status
    item.save(update_fields=['fulfillment_status'])

    messages.success(
        request,
        f'{item.product_name} status updated to {item.get_fulfillment_status_display()}.'
    )
    return redirect('seller_orders')
