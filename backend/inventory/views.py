from collections import defaultdict
from datetime import timedelta

from django.contrib.auth import authenticate
from django.db.models import ProtectedError, Q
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
from .serializers import (
    CategorySerializer,
    ProductSerializer,
    ShopSettingsSerializer,
    StockActionSerializer,
    StockBatchSerializer,
)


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

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "This category still has products, so it cannot be deleted."},
                status=http.HTTP_400_BAD_REQUEST,
            )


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
