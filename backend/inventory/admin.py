from django.contrib import admin

from .models import Category, MpesaPayment, Product, ShopSettings, StockAction, StockBatch

admin.site.register(ShopSettings)
admin.site.register(Category)
admin.site.register(Product)
admin.site.register(StockBatch)
admin.site.register(StockAction)
@admin.register(MpesaPayment)
class MpesaPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "product",
        "stock_batch",
        "customer_phone",
        "quantity",
        "total_amount",
        "status",
        "mpesa_receipt_number",
        "stock_deducted",
        "created_at",
    )
    list_filter = ("status", "stock_deducted", "created_at")
    search_fields = (
        "customer_phone",
        "merchant_request_id",
        "checkout_request_id",
        "mpesa_receipt_number",
        "product__name",
        "stock_batch__batch_number",
    )
