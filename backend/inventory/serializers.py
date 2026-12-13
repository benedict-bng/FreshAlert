from rest_framework import serializers

from .expiry import DEFAULT_WARNING_DAYS
from .models import Category, MpesaPayment, Product, ShopSettings, StockAction, StockBatch
from .services import ActionError, record_action


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(source="products.count", read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "product_count"]


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = ["id", "name", "sku", "category", "category_name"]


class ShopSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopSettings
        fields = ["shop_name", "warning_days"]

    def validate_warning_days(self, value):
        if value < 1 or value > 60:
            raise serializers.ValidationError("Choose between 1 and 60 days.")
        return value


class StockBatchSerializer(serializers.ModelSerializer):
    # Read-only, computed on the fly (never stored, so they never go stale).
    product_name = serializers.CharField(source="product.name", read_only=True)
    category = serializers.IntegerField(source="product.category_id", read_only=True)
    category_name = serializers.CharField(source="product.category.name", read_only=True)
    days_remaining = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    at_risk_value = serializers.SerializerMethodField()

    # Write-only helpers so the Add Stock form can register a new product in one step.
    new_product_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    new_product_category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), write_only=True, required=False
    )

    class Meta:
        model = StockBatch
        fields = [
            "id", "product", "product_name", "category", "category_name",
            "batch_number", "quantity_received", "quantity_remaining",
            "cost_per_unit", "selling_price", "date_received", "expiry_date",
            "is_actioned", "days_remaining", "status", "at_risk_value",
            "new_product_name", "new_product_category",
        ]
        read_only_fields = ["quantity_remaining", "is_actioned"]
        extra_kwargs = {"product": {"required": False}}
        # Duplicate batch numbers are checked by hand in create() for a friendlier message.
        validators = []

    def _warning_days(self):
        return self.context.get("warning_days", DEFAULT_WARNING_DAYS)

    def get_days_remaining(self, obj):
        return obj.days_remaining(self.context.get("today"))

    def get_status(self, obj):
        return obj.status(self._warning_days(), self.context.get("today"))

    def get_at_risk_value(self, obj):
        return float(obj.at_risk_value)

    def validate(self, attrs):
        if not self.instance:
            if not attrs.get("product") and not (attrs.get("new_product_name") or "").strip():
                raise serializers.ValidationError({"new_product_name": "Enter a product name."})
            if not attrs.get("product") and not attrs.get("new_product_category"):
                raise serializers.ValidationError({"new_product_category": "Choose a category."})

        received = attrs.get("date_received") or (self.instance.date_received if self.instance else None)
        expiry = attrs.get("expiry_date") or (self.instance.expiry_date if self.instance else None)
        if received and expiry and expiry < received:
            raise serializers.ValidationError({"expiry_date": "Expiry date cannot be before the date received."})
        return attrs

    def create(self, validated_data):
        name = (validated_data.pop("new_product_name", "") or "").strip()
        category = validated_data.pop("new_product_category", None)
        product = validated_data.get("product")
        if not product:
            product = Product.objects.filter(name__iexact=name).first()
            if not product:
                product = Product.objects.create(name=name, category=category)
            validated_data["product"] = product

        if StockBatch.objects.filter(
            product=product, batch_number__iexact=validated_data["batch_number"]
        ).exists():
            raise serializers.ValidationError(
                {"batch_number": f"Batch {validated_data['batch_number']} already exists for {product.name}."}
            )
        validated_data["quantity_remaining"] = validated_data["quantity_received"]
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("new_product_name", None)
        validated_data.pop("new_product_category", None)
        return super().update(instance, validated_data)


class StockActionSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="batch.product.name", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    category_name = serializers.CharField(source="batch.product.category.name", read_only=True)
    action_label = serializers.CharField(source="get_action_type_display", read_only=True)
    cost_value = serializers.SerializerMethodField()

    class Meta:
        model = StockAction
        fields = [
            "id", "batch", "product_name", "batch_number", "category_name",
            "action_type", "action_label", "quantity", "previous_price",
            "new_price", "notes", "created_at", "cost_value",
        ]
        read_only_fields = ["previous_price", "created_at"]
        extra_kwargs = {"quantity": {"required": False}}

    def get_cost_value(self, obj):
        return float(obj.cost_value)

    def create(self, validated_data):
        try:
            return record_action(
                batch=validated_data["batch"],
                action_type=validated_data["action_type"],
                quantity=validated_data.get("quantity", 0),
                new_price=validated_data.get("new_price"),
                notes=validated_data.get("notes", ""),
            )
        except ActionError as exc:
            raise serializers.ValidationError({"detail": str(exc)})


class MpesaPaymentInitiateSerializer(serializers.Serializer):
    stock_batch_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1)
    customer_phone = serializers.CharField(max_length=15)


class MpesaPaymentSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True, allow_null=True)
    batch_number = serializers.CharField(source="stock_batch.batch_number", read_only=True, allow_null=True)

    class Meta:
        model = MpesaPayment
        fields = [
            "id",
            "product",
            "product_name",
            "stock_batch",
            "batch_number",
            "customer_phone",
            "quantity",
            "unit_price",
            "total_amount",
            "merchant_request_id",
            "checkout_request_id",
            "mpesa_receipt_number",
            "status",
            "result_code",
            "result_description",
            "transaction_date",
            "stock_deducted",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
