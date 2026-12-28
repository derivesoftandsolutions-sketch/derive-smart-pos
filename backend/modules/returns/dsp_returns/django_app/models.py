import uuid

from django.db import models


class SalesReturn(models.Model):
    """A credit note: some items of one bill taken back. Never edited and never deleted."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=16, unique=True)
    seq = models.PositiveIntegerField(unique=True)
    invoice_id = models.UUIDField(db_index=True)
    invoice_number = models.CharField(max_length=16)
    reason = models.CharField(max_length=200)
    refund_method = models.CharField(max_length=8, blank=True, default="")      # cash | upi | card; empty when nothing was paid out
    subtotal_paise = models.BigIntegerField()          # items at their price on the bill
    discount_paise = models.BigIntegerField(default=0)
    tax_paise = models.BigIntegerField(default=0)      # the GST the credit note takes back
    total_paise = models.BigIntegerField()             # the credit note's value
    refund_paise = models.BigIntegerField(default=0)   # paid out to the customer
    wallet_back_paise = models.BigIntegerField(default=0)   # the part that went back onto the customer's store credit (the bill was paid with it)
    gift_back_paise = models.BigIntegerField(default=0)     # the part that went back onto the gift card the bill was paid with
    dues_paise = models.BigIntegerField(default=0)     # taken off what the customer owes (udhaar bills)
    customer_name = models.CharField(max_length=80, blank=True, default="")
    customer_phone = models.CharField(max_length=20, blank=True, default="")
    customer_id = models.UUIDField(null=True, blank=True)
    actor_id = models.CharField(max_length=40, blank=True, default="")
    actor_name = models.CharField(max_length=254, blank=True, default="")
    shop = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-seq"]


class ReturnLine(models.Model):
    ret = models.ForeignKey(SalesReturn, on_delete=models.PROTECT, related_name="lines")
    invoice_line_id = models.BigIntegerField(db_index=True)
    product_id = models.UUIDField()
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=40, blank=True, default="")
    hsn = models.CharField(max_length=8, blank=True, default="")
    unit = models.CharField(max_length=8)
    qty_milli = models.BigIntegerField()
    price_paise = models.BigIntegerField()
    cost_paise = models.BigIntegerField(null=True, blank=True)
    tax_bp = models.PositiveIntegerField(default=0)
    tax_inclusive = models.BooleanField(default=True)
    gross_paise = models.BigIntegerField()
    discount_paise = models.BigIntegerField(default=0)
    tax_paise = models.BigIntegerField(default=0)
    total_paise = models.BigIntegerField()
    restocked = models.BooleanField(default=True)      # False: the goods are damaged and did not go back on the shelf

    class Meta:
        ordering = ["id"]


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=40)
