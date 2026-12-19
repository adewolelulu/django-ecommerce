from django.contrib import admin

from .forms import ProductForm
from .models import Product, SavedItem


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductForm
    list_display = ("name", "category", "price", "stock", "low_stock")
    list_filter = ("category",)
    search_fields = ("name", "description")

    @admin.display(boolean=True, description="Low stock")
    def low_stock(self, product):
        return product.is_low_stock


@admin.register(SavedItem)
class SavedItemAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__username", "product__name")
