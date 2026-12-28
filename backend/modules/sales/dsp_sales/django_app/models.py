import uuid

from django.db import models


class Invoice(models.Model):
    """A saved bill. Never edited and never deleted: a wrong bill is cancelled with a reason (stock goes back) and stays on record."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=16, unique=True)
    seq = models.PositiveIntegerField(unique=True)
    status = models.CharField(max_length=10, default="active")  # active | cancelled
    cashier_id = models.CharField(max_length=40, blank=True, default="")
    cashier_name = models.CharField(max_length=254, blank=True, default="")
    counter_id = models.CharField(max_length=40, blank=True, default="")     # the billing counter (device) the bill was made on; empty on the owner's own PC
    counter_name = models.CharField(max_length=80, blank=True, default="")
    subtotal_paise = models.BigIntegerField()
    discount_paise = models.BigIntegerField(default=0)
    tax_paise = models.BigIntegerField(default=0)
    total_paise = models.BigIntegerField()
    pay_method = models.CharField(max_length=8)
    cash_given_paise = models.BigIntegerField(null=True, blank=True)
    customer_name = models.CharField(max_length=80, blank=True, default="")
    customer_phone = models.CharField(max_length=20, blank=True, default="")
    customer_email = models.CharField(max_length=120, blank=True, default="")
    customer_gstin = models.CharField(max_length=15, blank=True, default="")   # the buyer's GSTIN on the day: a bill with one is B2B
    place_of_supply = models.CharField(max_length=2, blank=True, default="")   # GST state code the sale is treated as made in; the shop's own state unless the customer is elsewhere
    customer_id = models.UUIDField(null=True, blank=True)       # the customer the bill was made for (set on every bill that has one, not only udhaar)
    wallet_paise = models.BigIntegerField(default=0)           # the part paid from the customer's store credit (advance)
    gift_paise = models.BigIntegerField(default=0)             # the part paid with a gift card
    gift_code = models.CharField(max_length=24, blank=True, default="")
    credit_paise = models.BigIntegerField(default=0)           # the part of the total the customer still owes from this bill (udhaar)
    offer_discount_paise = models.BigIntegerField(default=0)   # the part of the discount that came from offers (the rest is a coupon or a typed discount)
    offers = models.JSONField(default=list)                    # the offers that applied: [{id, name, amount_paise}]
    coupon_code = models.CharField(max_length=20, blank=True, default="")
    loyalty = models.JSONField(default=dict)                   # points on this bill: {earned, redeemed, discount_paise, balance}; empty when none
    gifts = models.JSONField(default=list)                     # free gifts handed over with the bill: [{id, name, qty}]
    # the shop's details as they were on the day, so an old bill reprints the same
    shop = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.CharField(max_length=254, blank=True, default="")
    cancel_reason = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        ordering = ["-seq"]


class InvoiceLine(models.Model):
    """One product on a bill, with the price, tax and purchase price AS THEY WERE at the time of sale (so later edits never change old profit)."""
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="lines")
    position = models.PositiveSmallIntegerField()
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

    class Meta:
        ordering = ["position"]


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=40)
