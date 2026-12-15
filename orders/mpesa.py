
import base64
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import requests
from django.conf import settings


def get_mpesa_base_url():
    if settings.MPESA_ENVIRONMENT == 'sandbox':
        return 'https://sandbox.safaricom.co.ke'

    if settings.MPESA_ENVIRONMENT == 'production':
        return 'https://api.safaricom.co.ke'

    raise ValueError('Invalid M-Pesa environment.')


def get_access_token():
    if not settings.MPESA_CONSUMER_KEY or not settings.MPESA_CONSUMER_SECRET:
        raise ValueError('M-Pesa Consumer Key and Secret are not configured.')

    url = f'{get_mpesa_base_url()}/oauth/v1/generate'

    response = requests.get(
        url,
        params={'grant_type': 'client_credentials'},
        auth=(
            settings.MPESA_CONSUMER_KEY,
            settings.MPESA_CONSUMER_SECRET,
        ),
        timeout=30,
    )

    response.raise_for_status()
    data = response.json()

    token = data.get('access_token')

    if not token:
        raise ValueError('Safaricom did not return an access token.')

    return token


def normalize_phone_number(phone):
    phone = ''.join(char for char in str(phone) if char.isdigit())

    if phone.startswith('0') and len(phone) == 10:
        phone = '254' + phone[1:]

    elif phone.startswith('7') and len(phone) == 9:
        phone = '254' + phone

    elif phone.startswith('1') and len(phone) == 9:
        phone = '254' + phone

    if len(phone) != 12 or not phone.startswith('254'):
        raise ValueError(
            'Enter a valid Kenyan M-Pesa number, e.g. 0712345678.'
        )

    return phone


def initiate_stk_push(phone, amount, order_id):
    if not settings.MPESA_SHORTCODE or not settings.MPESA_PASSKEY:
        raise ValueError('M-Pesa Shortcode or Passkey is not configured.')

    if not settings.MPESA_CALLBACK_URL.startswith('https://'):
        raise ValueError('A public HTTPS M-Pesa callback URL is required.')

    phone = normalize_phone_number(phone)

    amount = Decimal(str(amount))

    if amount <= 0 or amount != amount.to_integral_value():
        raise ValueError(
            'M-Pesa STK Push requires a positive whole-number KSh amount.'
        )

    amount = int(amount)

    shortcode = str(settings.MPESA_SHORTCODE)

    timestamp = datetime.now(
        ZoneInfo('Africa/Nairobi')
    ).strftime('%Y%m%d%H%M%S')

    password_string = shortcode + settings.MPESA_PASSKEY + timestamp

    password = base64.b64encode(
        password_string.encode('utf-8')
    ).decode('utf-8')

    token = get_access_token()

    url = (
        f'{get_mpesa_base_url()}'
        '/mpesa/stkpush/v1/processrequest'
    )

    payload = {
        'BusinessShortCode': shortcode,
        'Password': password,
        'Timestamp': timestamp,
        'TransactionType': 'CustomerPayBillOnline',
        'Amount': amount,
        'PartyA': phone,
        'PartyB': shortcode,
        'PhoneNumber': phone,
        'CallBackURL': settings.MPESA_CALLBACK_URL,
        'AccountReference': f'ORDER{order_id}',
        'TransactionDesc': f'Order {order_id}',
    }

    response = requests.post(
        url,
        json=payload,
        headers={
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
        },
        timeout=30,
    )

    response.raise_for_status()
    return response.json()

def query_stk_push(checkout_request_id):
    if not checkout_request_id:
        raise ValueError('Checkout request ID is required.')

    shortcode = str(settings.MPESA_SHORTCODE)

    timestamp = datetime.now(
        ZoneInfo('Africa/Nairobi')
    ).strftime('%Y%m%d%H%M%S')

    password_string = shortcode + settings.MPESA_PASSKEY + timestamp

    password = base64.b64encode(
        password_string.encode('utf-8')
    ).decode('utf-8')

    token = get_access_token()

    url = (
        f'{get_mpesa_base_url()}'
        '/mpesa/stkpushquery/v1/query'
    )

    payload = {
        'BusinessShortCode': shortcode,
        'Password': password,
        'Timestamp': timestamp,
        'CheckoutRequestID': checkout_request_id,
    }

    response = requests.post(
        url,
        json=payload,
        headers={
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
        },
        timeout=30,
    )

    response.raise_for_status()
    return response.json()
