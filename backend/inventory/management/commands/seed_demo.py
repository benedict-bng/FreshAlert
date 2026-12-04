from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from inventory.models import Category, Product, ShopSettings, StockAction, StockBatch
from inventory.services import record_action

# (product, category, batch, qty, cost, price, received_days_ago, expires_in_days)
BATCHES = [
    # The demo story: an older milk batch about to expire, plus a fresh delivery.
    ("Brookside Milk 500ml", "Dairy", "MIL-023", 20, 55, 65, 4, 2),
    ("Brookside Milk 500ml", "Dairy", "MIL-024", 40, 55, 65, 0, 10),
    ("Yoghurt 250ml", "Dairy", "YOG-011", 12, 60, 80, 5, 4),
    ("Yoghurt 250ml", "Dairy", "YOG-012", 24, 60, 80, 1, 12),
    ("Fresh Bread 400g", "Bakery", "BRD-210", 8, 45, 60, 4, -1),
    ("Fresh Bread 400g", "Bakery", "BRD-211", 25, 45, 60, 0, 3),
    ("Mandazi Pack", "Bakery", "MDZ-031", 10, 30, 45, 2, 0),
    ("Delmonte Juice 1L", "Beverages", "JUC-045", 15, 120, 160, 10, 18),
    ("Delmonte Juice 1L", "Beverages", "JUC-046", 18, 120, 160, 3, 40),
    ("Soda 500ml", "Beverages", "SOD-120", 48, 40, 55, 15, 90),
    ("Crisps 100g", "Snacks", "CRP-077", 30, 50, 70, 20, 5),
    ("Biscuits 200g", "Snacks", "BIS-008", 36, 35, 50, 30, 60),
    ("Cooking Oil 1L", "Groceries", "OIL-019", 20, 280, 340, 40, 200),
    ("Wheat Flour 2kg", "Groceries", "FLR-052", 30, 190, 225, 25, 120),
    ("Eggs Tray (30)", "Groceries", "EGG-014", 12, 420, 500, 6, 6),
]

# (batch_number, action, qty, new_price, days_ago)  -- history so the reports have data
HISTORY = [
    ("BRD-210", "disposed", 3, None, 0),
    ("CRP-077", "discounted", 0, 55, 1),
    ("YOG-011", "discounted", 0, 65, 1),
    ("OIL-019", "sold", 5, None, 2),
]


class Command(BaseCommand):
    help = "Create a demo manager account and sample Liz MiniMart stock (safe to re-run)."

    def handle(self, *args, **options):
        User = get_user_model()
        if not User.objects.filter(username="manager").exists():
            User.objects.create_user("manager", password="manager123")
            self.stdout.write("Created user manager / manager123")

        ShopSettings.load()
        today = timezone.localdate()

        if StockBatch.objects.exists():
            self.stdout.write("Stock already exists, skipping sample data.")
            return

        categories = {}
        for name in ["Dairy", "Bakery", "Beverages", "Snacks", "Groceries"]:
            categories[name], _ = Category.objects.get_or_create(name=name)

        for name, cat, number, qty, cost, price, rec, exp in BATCHES:
            product, _ = Product.objects.get_or_create(name=name, defaults={"category": categories[cat]})
            StockBatch.objects.create(
                product=product,
                batch_number=number,
                quantity_received=qty,
                quantity_remaining=qty,
                cost_per_unit=Decimal(cost),
                selling_price=Decimal(price),
                date_received=today - timedelta(days=rec),
                expiry_date=today + timedelta(days=exp),
            )

        for number, action, qty, new_price, days_ago in HISTORY:
            batch = StockBatch.objects.get(batch_number=number)
            record_action(
                batch,
                action,
                quantity=qty,
                new_price=Decimal(new_price) if new_price else None,
                created_at=timezone.now() - timedelta(days=days_ago),
            )

        # Older waste so the monthly chart has a trend (inserted straight into the log).
        for months_back, number, qty in [(1, "BIS-008", 4), (2, "SOD-120", 6), (3, "BRD-211", 5)]:
            batch = StockBatch.objects.get(batch_number=number)
            StockAction.objects.create(
                batch=batch,
                action_type="disposed",
                quantity=qty,
                created_at=timezone.now() - timedelta(days=30 * months_back),
            )

        self.stdout.write(self.style.SUCCESS("Sample data loaded. Log in with manager / manager123"))
