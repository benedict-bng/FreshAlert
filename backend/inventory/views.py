from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth import authenticate
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status as http
from rest_framework import viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .expiry import AT_RISK_STATUSES, EXPIRED, SAFE, SOON, TODAY
from .models import Category, Product, ShopSettings, StockAction, StockBatch
from .models import MpesaPayment
from .mpesa import DarajaError, initiate_stk_push, normalize_phone_number, parse_stk_callback
from .serializers import (
    CategorySerializer,
    ProductSerializer,
    ShopSettingsSerializer,
    StockActionSerializer,
    StockBatchSerializer,
    MpesaPaymentInitiateSerializer,
    MpesaPaymentSerializer,
)
from .services import ActionError, record_action


def money(value):
    return round(float(value or 0), 2)


def batch_context(request=None):
    return {
        "request": request,
        "warning_days": ShopSettings.load().warning_days,
        "today": timezone.localdate(),
    }


def in_stock_batches():
    return StockBatch.objects.select_related("product__category").filter(quantity_remaining__gt=0)


# ---------------------------------------------------------------- auth

@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    user = authenticate(
        username=request.data.get("username", ""),
        password=request.data.get("password", ""),
    )
    if not user:
        return Response({"detail": "Incorrect username or password."}, status=http.HTTP_400_BAD_REQUEST)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "username": user.username, "shop_name": ShopSettings.load().shop_name})


@api_view(["GET"])
def me(request):
    return Response({"username": request.user.username, "shop_name": ShopSettings.load().shop_name})


# ---------------------------------------------------------------- CRUD

class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related("category")
    serializer_class = ProductSerializer


class StockBatchViewSet(viewsets.ModelViewSet):
    queryset = StockBatch.objects.select_related("product__category")
    serializer_class = StockBatchSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx.update(batch_context())
        return ctx

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        search = params.get("search")
        if search:
            qs = qs.filter(Q(product__name__icontains=search) | Q(batch_number__icontains=search))
        category = params.get("category")
        if category:
            qs = qs.filter(product__category_id=category)
        if params.get("include_empty") != "true":
            qs = qs.filter(quantity_remaining__gt=0)
        return qs

    def list(self, request, *args, **kwargs):
        ctx = self.get_serializer_context()
        batches = list(self.filter_queryset(self.get_queryset()))
        wanted = request.query_params.get("status")
        if wanted:
            batches = [b for b in batches if b.status(ctx["warning_days"], ctx["today"]) == wanted]
        return Response(self.get_serializer(batches, many=True).data)


class StockActionViewSet(viewsets.ModelViewSet):
    queryset = StockAction.objects.select_related("batch__product__category")
    serializer_class = StockActionSerializer
    http_method_names = ["get", "post", "head", "options"]  # actions are an audit log

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get("batch"):
            qs = qs.filter(batch_id=params["batch"])
        if params.get("action_type"):
            qs = qs.filter(action_type=params["action_type"])
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())[:200]
        return Response(self.get_serializer(qs, many=True).data)


class SettingsView(APIView):
    def get(self, request):
        return Response(ShopSettingsSerializer(ShopSettings.load()).data)

    def put(self, request):
        serializer = ShopSettingsSerializer(ShopSettings.load(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    patch = put


# ---------------------------------------------------------------- alerts

class AlertsView(APIView):
    """At-risk batches (expired, expires today, expiring soon), most urgent first."""

    def get(self, request):
        ctx = batch_context(request)
        qs = in_stock_batches()
        if request.query_params.get("category"):
            qs = qs.filter(product__category_id=request.query_params["category"])
        if request.query_params.get("hide_actioned") == "true":
            qs = qs.filter(is_actioned=False)

        at_risk = [b for b in qs if b.status(ctx["warning_days"], ctx["today"]) in AT_RISK_STATUSES]
        at_risk.sort(key=lambda b: (b.days_remaining(ctx["today"]), b.product.name))
        return Response(StockBatchSerializer(at_risk, many=True, context=ctx).data)


# ---------------------------------------------------------------- dashboard

def classify(batches, ctx):
    buckets = defaultdict(list)
    for b in batches:
        buckets[b.status(ctx["warning_days"], ctx["today"])].append(b)
    return buckets


class DashboardView(APIView):
    def get(self, request):
        ctx = batch_context(request)
        batches = list(in_stock_batches())
        buckets = classify(batches, ctx)

        soon = buckets[SOON] + buckets[TODAY]
        expired = buckets[EXPIRED]
        at_risk = soon + expired
        at_risk_value = sum(b.at_risk_value for b in at_risk)

        urgent = sorted(at_risk, key=lambda b: (b.days_remaining(ctx["today"]), b.product.name))[:6]

        return Response({
            "shop_name": ShopSettings.load().shop_name,
            "warning_days": ctx["warning_days"],
            "total_batches": len(batches),
            "expiring_soon": len(soon),
            "already_expired": len(expired),
            "at_risk_value": money(at_risk_value),
            "urgent": StockBatchSerializer(urgent, many=True, context=ctx).data,
            "distribution": [
                {"name": "Safe", "key": SAFE, "value": len(buckets[SAFE])},
                {"name": "Expiring soon", "key": SOON, "value": len(soon)},
                {"name": "Expired", "key": EXPIRED, "value": len(expired)},
            ],
        })


# ---------------------------------------------------------------- reports

class ReportsView(APIView):
    def get(self, request):
        ctx = batch_context(request)
        batches = list(in_stock_batches())
        buckets = classify(batches, ctx)
        soon = buckets[SOON] + buckets[TODAY]
        expired = buckets[EXPIRED]

        actions = list(StockAction.objects.select_related("batch__product__category"))
        waste_actions = [a for a in actions if a.action_type in StockAction.WASTE]
        donated = [a for a in actions if a.action_type == StockAction.DONATED]
        discounted_batches = {a.batch_id for a in actions if a.action_type == StockAction.DISCOUNTED}

        waste_by_category = defaultdict(float)
        for a in waste_actions:
            waste_by_category[a.batch.product.category.name] += float(a.cost_value)

        # Last 6 calendar months, oldest first, so the chart always has a full axis.
        today = ctx["today"]
        months = []
        year, month = today.year, today.month
        for _ in range(6):
            months.append((year, month))
            month -= 1
            if month == 0:
                month, year = 12, year - 1
        months.reverse()
        monthly = {m: 0.0 for m in months}
        for a in waste_actions:
            local = timezone.localtime(a.created_at)
            key = (local.year, local.month)
            if key in monthly:
                monthly[key] += float(a.cost_value)

        category_expiry = defaultdict(int)
        for b in expired + soon:
            category_expiry[b.product.category.name] += 1

        return Response({
            "summary": {
                "expired_stock_value": money(sum(b.at_risk_value for b in expired)),
                "batches_approaching_expiry": len(soon),
                "units_wasted": sum(a.quantity for a in waste_actions),
                "waste_value": money(sum(a.cost_value for a in waste_actions)),
                "units_donated": sum(a.quantity for a in donated),
                "batches_discounted": len(discounted_batches),
            },
            "distribution": [
                {"name": "Safe", "key": SAFE, "value": len(buckets[SAFE])},
                {"name": "Expiring soon", "key": SOON, "value": len(soon)},
                {"name": "Expired", "key": EXPIRED, "value": len(expired)},
            ],
            "waste_by_category": [
                {"category": name, "value": round(value, 2)}
                for name, value in sorted(waste_by_category.items(), key=lambda kv: -kv[1])
            ],
            "monthly_waste": [
                {"month": f"{y}-{m:02d}", "value": round(monthly[(y, m)], 2)} for (y, m) in months
            ],
            "expiry_by_category": [
                {"category": name, "value": count}
                for name, count in sorted(category_expiry.items(), key=lambda kv: -kv[1])
            ],
        })


# ---------------------------------------------------------------- M-Pesa sandbox payments

class MpesaPaymentInitiateView(APIView):
    def post(self, request):
        serializer = MpesaPaymentInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        batch_id = serializer.validated_data["stock_batch_id"]
        quantity = serializer.validated_data["quantity"]

        try:
            phone = normalize_phone_number(serializer.validated_data["customer_phone"])
        except DarajaError as exc:
            return Response({"customer_phone": [str(exc)]}, status=http.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            batch = StockBatch.objects.select_for_update().select_related("product").filter(
                pk=batch_id,
                quantity_remaining__gt=0,
            ).first()
            if not batch:
                return Response(
                    {"detail": "The stock batch was not found or has no stock remaining."},
                    status=http.HTTP_404_NOT_FOUND,
                )
            if quantity > batch.quantity_remaining:
                return Response(
                    {"quantity": [f"Only {batch.quantity_remaining} unit(s) are available."]},
                    status=http.HTTP_400_BAD_REQUEST,
                )

            unit_price = Decimal(batch.selling_price).quantize(Decimal("0.01"))
            discount = StockAction.objects.filter(
                batch=batch,
                action_type=StockAction.DISCOUNTED,
                new_price=unit_price,
            ).order_by("-created_at", "-id").first()
            if not discount:
                return Response(
                    {"detail": "Only batches with an active discounted price can be purchased."},
                    status=http.HTTP_400_BAD_REQUEST,
                )
            total_amount = (unit_price * quantity).quantize(Decimal("0.01"))
            if total_amount != total_amount.to_integral_value():
                return Response(
                    {"detail": "The sandbox STK Push requires a whole-KSh total amount."},
                    status=http.HTTP_400_BAD_REQUEST,
                )

            payment = MpesaPayment.objects.create(
                stock_batch=batch,
                product=batch.product,
                customer_phone=phone,
                quantity=quantity,
                unit_price=unit_price,
                total_amount=total_amount,
            )

        try:
            daraja_response = initiate_stk_push(
                phone_number=phone,
                amount=int(total_amount),
                account_reference=f"FA-{batch.id}",
                transaction_desc="FreshAlert purchase",
            )
        except DarajaError as exc:
            payment.status = MpesaPayment.FAILED
            payment.result_description = str(exc)
            payment.save(update_fields=["status", "result_description", "updated_at"])
            return Response(
                {"detail": str(exc)},
                status=http.HTTP_502_BAD_GATEWAY,
            )

        response_code = str(daraja_response.get("ResponseCode", ""))
        merchant_request_id = daraja_response.get("MerchantRequestID")
        checkout_request_id = daraja_response.get("CheckoutRequestID")

        if response_code != "0" or not merchant_request_id or not checkout_request_id:
            payment.status = MpesaPayment.FAILED
            payment.result_code = int(response_code) if response_code.isdigit() else None
            payment.result_description = (
                daraja_response.get("ResponseDescription")
                or daraja_response.get("errorMessage")
                or "Daraja rejected the STK Push request."
            )
            payment.save(
                update_fields=[
                    "status",
                    "result_code",
                    "result_description",
                    "updated_at",
                ]
            )
            return Response(
                {"detail": payment.result_description},
                status=http.HTTP_400_BAD_REQUEST,
            )

        payment.merchant_request_id = merchant_request_id
        payment.checkout_request_id = checkout_request_id
        payment.result_code = 0
        payment.result_description = daraja_response.get(
            "ResponseDescription",
            "STK Push request accepted.",
        )
        payment.save(
            update_fields=[
                "merchant_request_id",
                "checkout_request_id",
                "result_code",
                "result_description",
                "updated_at",
            ]
        )

        return Response(
            {
                "payment": MpesaPaymentSerializer(payment).data,
                "customer_message": daraja_response.get(
                    "CustomerMessage",
                    "Check your phone for the M-Pesa prompt.",
                ),
                "sandbox": True,
            },
            status=http.HTTP_201_CREATED,
        )


@api_view(["POST"])
@permission_classes([AllowAny])
def mpesa_callback(request):
    parsed = parse_stk_callback(request.data)
    checkout_request_id = parsed["checkout_request_id"]
    merchant_request_id = parsed["merchant_request_id"]

    if not checkout_request_id and not merchant_request_id:
        return Response(
            {"ResultCode": 1, "ResultDesc": "Missing transaction reference."},
            status=http.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        payment = None
        if checkout_request_id:
            payment = MpesaPayment.objects.select_for_update().filter(
                checkout_request_id=checkout_request_id
            ).first()
        if not payment and merchant_request_id:
            payment = MpesaPayment.objects.select_for_update().filter(
                merchant_request_id=merchant_request_id
            ).first()

        if not payment:
            return Response(
                {"ResultCode": 1, "ResultDesc": "Unknown transaction."},
                status=http.HTTP_404_NOT_FOUND,
            )

        if payment.status != MpesaPayment.PENDING:
            return Response(
                {"ResultCode": 0, "ResultDesc": "Callback already processed."},
                status=http.HTTP_200_OK,
            )

        payment.merchant_request_id = (
            parsed["merchant_request_id"] or payment.merchant_request_id
        )
        payment.checkout_request_id = (
            parsed["checkout_request_id"] or payment.checkout_request_id
        )
        payment.result_code = parsed["result_code"]
        payment.result_description = parsed["result_description"]
        payment.transaction_date = parsed["transaction_date"]

        if parsed["successful"]:
            payment.mpesa_receipt_number = parsed["mpesa_receipt_number"]

            callback_amount = parsed["callback_amount"]
            try:
                callback_amount = Decimal(str(callback_amount)).quantize(Decimal("0.01"))
            except (TypeError, ValueError, InvalidOperation):
                callback_amount = None

            receipt_conflict = (
                parsed["mpesa_receipt_number"]
                and MpesaPayment.objects.filter(
                    mpesa_receipt_number=parsed["mpesa_receipt_number"]
                ).exclude(pk=payment.pk).exists()
            )
            callback_invalid = (
                callback_amount != Decimal(payment.total_amount).quantize(Decimal("0.01"))
                or not parsed["mpesa_receipt_number"]
                or receipt_conflict
            )
            if callback_invalid:
                payment.status = MpesaPayment.FAILED
                if not parsed["mpesa_receipt_number"]:
                    payment.result_description = "Successful callback did not include an M-Pesa receipt number."
                elif callback_amount != Decimal(payment.total_amount).quantize(Decimal("0.01")):
                    payment.result_description = "Callback amount did not match the recorded payment amount."
                else:
                    payment.result_description = "M-Pesa receipt number was already used by another payment."
                payment.save(
                    update_fields=[
                        "merchant_request_id",
                        "checkout_request_id",
                        "mpesa_receipt_number",
                        "result_code",
                        "result_description",
                        "transaction_date",
                        "status",
                        "updated_at",
                    ]
                )
                return Response(
                    {"ResultCode": 0, "ResultDesc": "Callback validation failed."},
                    status=http.HTTP_200_OK,
                )

            if payment.stock_deducted:
                return Response(
                    {"ResultCode": 0, "ResultDesc": "Callback already processed."},
                    status=http.HTTP_200_OK,
                )
            if not payment.stock_batch_id:
                payment.status = MpesaPayment.SUCCESSFUL
                payment.result_description = (
                    "Payment succeeded after the related stock was deleted; the sale could not be fulfilled."
                )
                payment.save(
                    update_fields=[
                        "merchant_request_id",
                        "checkout_request_id",
                        "mpesa_receipt_number",
                        "result_code",
                        "result_description",
                        "transaction_date",
                        "status",
                        "updated_at",
                    ]
                )
                return Response(
                    {"ResultCode": 0, "ResultDesc": "Payment recorded; stock unavailable."},
                    status=http.HTTP_200_OK,
                )

            batch = StockBatch.objects.select_for_update().select_related("product").get(
                pk=payment.stock_batch_id
            )
            if payment.quantity > batch.quantity_remaining:
                payment.status = MpesaPayment.FAILED
                payment.result_description = (
                    "Payment succeeded, but insufficient stock remained to fulfil the purchase."
                )
                payment.save(
                    update_fields=[
                        "merchant_request_id",
                        "checkout_request_id",
                        "mpesa_receipt_number",
                        "result_code",
                        "result_description",
                        "transaction_date",
                        "status",
                        "updated_at",
                    ]
                )
                return Response(
                    {"ResultCode": 0, "ResultDesc": "Payment recorded; stock unavailable."},
                    status=http.HTTP_200_OK,
                )

            try:
                record_action(
                    batch=batch,
                    action_type=StockAction.SOLD,
                    quantity=payment.quantity,
                    notes=f"M-Pesa sandbox sale {payment.mpesa_receipt_number or payment.checkout_request_id}",
                )
            except ActionError as exc:
                payment.status = MpesaPayment.FAILED
                payment.result_description = str(exc)
                payment.save(
                    update_fields=[
                        "merchant_request_id",
                        "checkout_request_id",
                        "mpesa_receipt_number",
                        "result_code",
                        "result_description",
                        "transaction_date",
                        "status",
                        "updated_at",
                    ]
                )
                return Response(
                    {"ResultCode": 0, "ResultDesc": "Payment recorded; stock action failed."},
                    status=http.HTTP_200_OK,
                )

            payment.stock_deducted = True
            payment.status = MpesaPayment.SUCCESSFUL
        else:
            payment.status = MpesaPayment.FAILED

        payment.save(
            update_fields=[
                "merchant_request_id",
                "checkout_request_id",
                "result_code",
                "result_description",
                "transaction_date",
                "status",
                "mpesa_receipt_number",
                "stock_deducted",
                "updated_at",
            ]
        )

    return Response(
        {"ResultCode": 0, "ResultDesc": "Callback accepted."},
        status=http.HTTP_200_OK,
    )


class MpesaPaymentStatusView(APIView):
    def get(self, request, payment_id):
        payment = MpesaPayment.objects.filter(pk=payment_id).first()
        if not payment:
            return Response(
                {"detail": "Payment not found."},
                status=http.HTTP_404_NOT_FOUND,
            )
        return Response(MpesaPaymentSerializer(payment).data)
