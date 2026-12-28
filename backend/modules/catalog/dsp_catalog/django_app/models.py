import uuid

from django.db import models


class Category(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    name_key = models.CharField(max_length=120, unique=True)  # lower-cased name: "Oil" and "oil" are the same category
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=40, unique=True, null=True, blank=True)      # shop's own item code (SKU)
    barcode = models.CharField(max_length=40, unique=True, null=True, blank=True)
    name = models.CharField(max_length=120, db_index=True)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    brand = models.ForeignKey("masters.Brand", null=True, blank=True, on_delete=models.PROTECT, related_name="+")  # masters are hidden, never deleted
    unit = models.CharField(max_length=8, default="pcs")  # a code from the masters' units
    price_paise = models.BigIntegerField()
    cost_paise = models.BigIntegerField(null=True, blank=True)   # purchase price; empty = not entered, so no profit is shown
    mrp_paise = models.BigIntegerField(null=True, blank=True)    # printed maximum retail price; empty = none
    tax_inclusive = models.BooleanField(default=True)   # does the price already contain GST? (a setting per product)
    tax = models.ForeignKey("masters.Tax", null=True, blank=True, on_delete=models.PROTECT, related_name="+")  # empty = no tax (0%)
    hsn = models.CharField(max_length=8, blank=True, default="")
    track_stock = models.BooleanField(default=True)
    stock_milli = models.BigIntegerField(default=0)
    reorder_milli = models.BigIntegerField(null=True, blank=True)  # empty = the shop-wide default level
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class ProductImage(models.Model):
    """Up to 3 pictures per product, one of them primary. Files live under the media folder; rows hold the relative paths."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    path = models.CharField(max_length=200)        # the picture, at most 1200 px
    thumb_path = models.CharField(max_length=200)  # the small one for lists
    is_primary = models.BooleanField(default=False)
    position = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class StockMovement(models.Model):
    """Append-only: stock changes by adding a row here, never by editing one."""
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    delta_milli = models.BigIntegerField()
    balance_milli = models.BigIntegerField()
    reason = models.CharField(max_length=16)
    note = models.CharField(max_length=200, blank=True, default="")
    actor_name = models.CharField(max_length=254, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=200)
