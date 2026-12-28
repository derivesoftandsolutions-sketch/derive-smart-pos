import uuid

from django.db import models


class Offer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=8)                       # percent | amount | bxgy
    percent_bp = models.IntegerField(default=0)                 # percent: 1000 = 10%
    amount_paise = models.BigIntegerField(default=0)            # amount: rupees off each unit
    buy_qty = models.IntegerField(default=0)                    # bxgy: buy this many ...
    free_qty = models.IntegerField(default=0)                   # ... and get this many free
    scope = models.CharField(max_length=8, default="all")       # all | category | product
    scope_ids = models.JSONField(default=list)                  # category or product ids
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)               # switched off, never deleted
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Coupon(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=20, unique=True)
    kind = models.CharField(max_length=8)                       # percent | amount
    percent_bp = models.IntegerField(default=0)
    amount_paise = models.BigIntegerField(default=0)
    min_bill_paise = models.BigIntegerField(default=0)          # the bill (after offers) must be at least this
    max_discount_paise = models.BigIntegerField(default=0)      # cap for a percent coupon; 0 = no cap
    usage_limit = models.IntegerField(default=0)                # how many bills may use it; 0 = unlimited
    auto = models.BooleanField(default=False)                   # applied by itself when the bill reaches min_bill_paise, no code typed
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CouponUse(models.Model):
    """One bill that used a coupon. Released (kept, marked) when the bill is cancelled so the coupon can be used again."""
    coupon = models.ForeignKey(Coupon, on_delete=models.PROTECT, related_name="uses")
    invoice_id = models.UUIDField(db_index=True)
    discount_paise = models.BigIntegerField()
    released = models.BooleanField(default=False)
    at = models.DateTimeField(auto_now_add=True)


class Gift(models.Model):
    """A free gift given when the bill has enough of the chosen products (or categories). Not an offer on price: the customer takes the gift home."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=60)
    image_path = models.CharField(max_length=200, blank=True, default="")      # under the media folder; empty = no picture
    image_version = models.CharField(max_length=32, blank=True, default="")    # changes with the picture so browsers do not show the old one
    scope = models.CharField(max_length=8, default="product")                  # product | category
    scope_ids = models.JSONField(default=list)
    buy_qty = models.IntegerField(default=1)                                   # one gift for every this many units bought
    trigger = models.CharField(max_length=5, default="qty")                    # qty: units bought | spend: the bill reaches min_bill_paise
    min_bill_paise = models.BigIntegerField(default=0)                         # spend: the bill (after offers) must be at least this
    worth_paise = models.BigIntegerField(default=0)                            # what the gift is worth, printed on the bill; 0 = not shown
    stock = models.IntegerField(null=True, blank=True)                         # gifts left; empty = not counted
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class GiftGiven(models.Model):
    """A gift handed over with a bill. The name is kept as it was; the gift itself may be deleted later."""
    gift_id = models.UUIDField(db_index=True)
    invoice_id = models.UUIDField(db_index=True)
    name = models.CharField(max_length=60)
    qty = models.IntegerField()
    released = models.BooleanField(default=False)
    at = models.DateTimeField(auto_now_add=True)


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=40)
