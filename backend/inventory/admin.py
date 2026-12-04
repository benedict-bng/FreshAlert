from django.contrib import admin

from .models import Category, Product, ShopSettings, StockAction, StockBatch

admin.site.register(ShopSettings)
admin.site.register(Category)
admin.site.register(Product)
admin.site.register(StockBatch)
admin.site.register(StockAction)
