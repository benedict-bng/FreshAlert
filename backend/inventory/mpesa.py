import base64
import json
from datetime import datetime
from urllib import error, request

from django.conf import settings
from django.utils import timezone


class DarajaError(Exception):
    """Raised for configuration, authentication or Daraja API failures."""


def daraja_base_url():
    if settings.MPESA_ENVIRONMENT != "sandbox":
        raise DarajaError("Only MPESA_ENVIRONMENT=sandbox is supported.")
    return "https://sandbox.safaricom.co.ke"


def mpesa_timestamp():
    return timezone.localtime().strftime("%Y%m%d%H%M%S")


def generate_stk_password(timestamp):
    passkey = settings.MPESA_PASSKEY
    if not passkey:
        raise DarajaError("MPESA_PASSKEY is not configured.")
    value = f"{settings.MPESA_SHORTCODE}{passkey}{timestamp}".encode("utf-8")
    return base64.b64encode(value).decode("ascii")


def validate_configuration():
    missing = []
    if str(settings.MPESA_SHORTCODE) != "174379":
        missing.append("MPESA_SHORTCODE=174379")
    if not settings.MPESA_CONSUMER_KEY:
        missing.append("MPESA_CONSUMER_KEY")
    if not settings.MPESA_CONSUMER_SECRET:
        missing.append("MPESA_CONSUMER_SECRET")
    if not settings.MPESA_PASSKEY:
        missing.append("MPESA_PASSKEY")
    if not settings.MPESA_CALLBACK_URL:
        missing.append("MPESA_CALLBACK_URL")
    elif not settings.MPESA_CALLBACK_URL.startswith("https://"):
        missing.append("MPESA_CALLBACK_URL must use HTTPS")
    if settings.MPESA_ENVIRONMENT != "sandbox":
        missing.append("MPESA_ENVIRONMENT=sandbox")
    if missing:
        raise DarajaError(
            "Missing M-Pesa sandbox configuration: " + ", ".join(missing)
        )


def _post_json(url, payload, headers):
    encoded = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=encoded,
        headers=headers,
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=20) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            body = {}
        detail = body.get("errorMessage") or body.get("error_description")
        raise DarajaError(detail or f"Daraja returned HTTP {exc.code}.") from exc
    except error.URLError as exc:
        raise DarajaError("Could not connect to the M-Pesa sandbox.") from exc
    except TimeoutError as exc:
        raise DarajaError("The M-Pesa sandbox request timed out.") from exc
    except json.JSONDecodeError as exc:
        raise DarajaError("Daraja returned an invalid JSON response.") from exc


def _get_json(url, headers):
    req = request.Request(
        url,
        headers=headers,
        method="GET",
    )
    try:
        with request.urlopen(req, timeout=20) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            body = {}
        detail = body.get("errorMessage") or body.get("error_description")
        raise DarajaError(detail or f"Daraja returned HTTP {exc.code}.") from exc
    except error.URLError as exc:
        raise DarajaError("Could not connect to the M-Pesa sandbox.") from exc
    except TimeoutError as exc:
        raise DarajaError("The M-Pesa sandbox request timed out.") from exc
    except json.JSONDecodeError as exc:
        raise DarajaError("Daraja returned an invalid JSON response.") from exc


def generate_access_token():
    validate_configuration()
    credentials = (
        f"{settings.MPESA_CONSUMER_KEY}:{settings.MPESA_CONSUMER_SECRET}"
    )
    encoded = base64.b64encode(credentials.encode("utf-8")).decode("ascii")
    url = f"{daraja_base_url()}/oauth/v1/generate?grant_type=client_credentials"
    result = _get_json(
        url,
        {
            "Accept": "application/json",
            "Authorization": f"Basic {encoded}",
        },
    )
    access_token = result.get("access_token")
    if not access_token:
        raise DarajaError("Daraja did not return an OAuth access token.")
    return access_token


def normalize_phone_number(phone):
    phone = "".join(ch for ch in str(phone).strip() if ch.isdigit())
    if phone.startswith("0") and len(phone) == 10:
        phone = "254" + phone[1:]
    elif phone.startswith("254") and len(phone) == 12:
        pass
    else:
        raise DarajaError("Enter a valid Kenyan phone number.")
    if len(phone) != 12 or not phone.startswith("254"):
        raise DarajaError("Enter a valid Kenyan phone number.")
    return phone


def initiate_stk_push(phone_number, amount, account_reference, transaction_desc):
    validate_configuration()
    phone_number = normalize_phone_number(phone_number)
    amount = int(amount)
    if amount < 1:
        raise DarajaError("Payment amount must be at least KSh 1.")

    timestamp = mpesa_timestamp()
    access_token = generate_access_token()
    payload = {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": generate_stk_password(timestamp),
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": amount,
        "PartyA": phone_number,
        "PartyB": settings.MPESA_SHORTCODE,
        "PhoneNumber": phone_number,
        "CallBackURL": settings.MPESA_CALLBACK_URL,
        "AccountReference": str(account_reference)[:12],
        "TransactionDesc": str(transaction_desc)[:13],
    }
    url = f"{daraja_base_url()}/mpesa/stkpush/v1/processrequest"
    return _post_json(
        url,
        payload,
        {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {access_token}",
        },
    )


def parse_stk_callback(callback_payload):
    """Extract callback fields without changing payment or stock state."""
    body = callback_payload.get("Body", {}).get("stkCallback", {})
    merchant_request_id = body.get("MerchantRequestID")
    checkout_request_id = body.get("CheckoutRequestID")
    result_code = body.get("ResultCode")
    result_description = body.get("ResultDesc", "")

    mpesa_receipt_number = None
    transaction_date = None
    callback_amount = None

    if result_code == 0:
        metadata = body.get("CallbackMetadata", {}).get("Item", [])
        values = {
            item.get("Name"): item.get("Value")
            for item in metadata
            if isinstance(item, dict)
        }
        mpesa_receipt_number = values.get("MpesaReceiptNumber")
        callback_amount = values.get("Amount")
        raw_transaction_date = values.get("TransactionDate")
        if raw_transaction_date:
            try:
                parsed = datetime.strptime(
                    str(raw_transaction_date),
                    "%Y%m%d%H%M%S",
                )
                transaction_date = timezone.make_aware(parsed)
            except ValueError:
                transaction_date = None

    return {
        "merchant_request_id": merchant_request_id,
        "checkout_request_id": checkout_request_id,
        "result_code": result_code,
        "result_description": result_description,
        "mpesa_receipt_number": mpesa_receipt_number,
        "callback_amount": callback_amount,
        "transaction_date": transaction_date,
        "successful": result_code == 0,
    }
