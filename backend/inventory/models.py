from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from .expiry import DEFAULT_WARNING_DAYS, days_remaining, expiry_status


class ShopSettings(models.Model):
    """Single-row table holding shop-wide settings."""

    shop_name = models.CharField(max_length=120, default="Liz MiniMart")
    warning_days = models.PositiveIntegerField(default=DEFAULT_WARNING_DAYS)

    class Meta:
        verbose_name_plural = "shop settings"

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return self.shop_name


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Product(models.Model):
    """What the shop sells. Expiry dates do NOT live here; they live on batches."""

    name = models.CharField(max_length=150, unique=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="products")
    sku = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class StockBatch(models.Model):
    """One delivery of a product. Same product, different delivery = different expiry."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="batches")
    batch_number = models.CharField(max_length=50)
    quantity_received = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    quantity_remaining = models.PositiveIntegerField()
    cost_per_unit = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    selling_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    date_received = models.DateField(default=timezone.localdate)
    expiry_date = models.DateField()
    is_actioned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["expiry_date", "id"]
        verbose_name_plural = "stock batches"
        constraints = [
            models.UniqueConstraint(fields=["product", "batch_number"], name="unique_batch_per_product"),
        ]

    def __str__(self):
        return f"{self.product.name} [{self.batch_number}]"

    def days_remaining(self, today=None):
        return days_remaining(self.expiry_date, today or timezone.localdate())

    def status(self, warning_days=DEFAULT_WARNING_DAYS, today=None):
        return expiry_status(self.days_remaining(today), warning_days)

    @property
    def at_risk_value(self):
        """Quantity x Unit Cost for what is still on hand."""
        return self.quantity_remaining * self.cost_per_unit


class StockAction(models.Model):
    DISCOUNTED = "discounted"
    SOLD = "sold"
    REMOVED = "removed"
    DISPOSED = "disposed"
    DONATED = "donated"

    ACTION_CHOICES = [
        (DISCOUNTED, "Discounted"),
        (SOLD, "Sold"),
        (REMOVED, "Removed"),
        (DISPOSED, "Disposed"),
        (DONATED, "Donated"),
    ]

    # Actions that take units out of stock.
    REDUCING = (SOLD, REMOVED, DISPOSED, DONATED)
    # Actions counted as waste (cost lost). Donations are tracked but not counted as waste cost.
    WASTE = (REMOVED, DISPOSED)

    batch = models.ForeignKey(StockBatch, on_delete=models.CASCADE, related_name="actions")
    action_type = models.CharField(max_length=20, choices=ACTION_CHOICES)
    quantity = models.PositiveIntegerField(default=0)
    previous_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    new_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.get_action_type_display()} - {self.batch}"

    @property
    def cost_value(self):
        return self.quantity * self.batch.cost_per_unit


class MpesaPayment(models.Model):
    PENDING = "PENDING"
    SUCCESSFUL = "SUCCESSFUL"
    FAILED = "FAILED"

    STATUS_CHOICES = [
        (PENDING, "Pending"),
        (SUCCESSFUL, "Successful"),
        (FAILED, "Failed"),
    ]

    stock_batch = models.ForeignKey(
        StockBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mpesa_payments",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mpesa_payments",
    )
    customer_phone = models.CharField(max_length=15)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    merchant_request_id = models.CharField(max_length=100, null=True, blank=True, unique=True)
    checkout_request_id = models.CharField(max_length=100, null=True, blank=True, unique=True)
    mpesa_receipt_number = models.CharField(max_length=50, null=True, blank=True, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    result_code = models.IntegerField(null=True, blank=True)
    result_description = models.CharField(max_length=255, blank=True)
    transaction_date = models.DateTimeField(null=True, blank=True)
    stock_deducted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1),
                name="mpesa_payment_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=Decimal("0.01")),
                name="mpesa_payment_unit_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(total_amount__gte=Decimal("0.01")),
                name="mpesa_payment_total_positive",
            ),
        ]
