import uuid

from django.db import models


class Supplier(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    phone = models.CharField(max_length=10, blank=True, default="", db_index=True)
    address = models.CharField(max_length=200, blank=True, default="")
    gstin = models.CharField(max_length=15, blank=True, default="")
    note = models.CharField(max_length=200, blank=True, default="")
    balance_paise = models.BigIntegerField(default=0)   # what the shop owes this supplier; always the sum of the entries
    is_active = models.BooleanField(default=True)       # hidden, never deleted
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]


class SupplierEntry(models.Model):
    """One line of a supplier's account. Never edited or deleted; a mistake is corrected with a new entry."""
    id = models.BigAutoField(primary_key=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="entries")
    kind = models.CharField(max_length=16)               # purchase | purchase_cancel | payment | adjust
    amount_paise = models.BigIntegerField()              # + the shop owes more, - the shop paid or was forgiven
    method = models.CharField(max_length=8, blank=True, default="")
    purchase_id = models.UUIDField(null=True, blank=True)
    ref = models.CharField(max_length=40, blank=True, default="")
    note = models.CharField(max_length=200, blank=True, default="")
    by = models.CharField(max_length=254, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Purchase(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=20, unique=True)          # PUR-0001, or PRD-0001 for production
    kind = models.CharField(max_length=10, default="purchase")     # purchase (bought from a supplier) | production (made by the shop)
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.PROTECT, related_name="purchases")
    supplier_name = models.CharField(max_length=80, blank=True, default="")   # kept on the purchase as it was
    supplier_gstin = models.CharField(max_length=15, blank=True, default="")  # the supplier's GSTIN on the day: tax on this purchase can be claimed back only with one
    supply_state = models.CharField(max_length=2, blank=True, default="")     # the supplier's state code (from the GSTIN): same as the shop = CGST + SGST, other = IGST
    bill_no = models.CharField(max_length=40, blank=True, default="")         # the supplier's own bill number
    date = models.DateField()
    total_paise = models.BigIntegerField()
    paid_paise = models.BigIntegerField(default=0)
    method = models.CharField(max_length=8, blank=True, default="")
    note = models.CharField(max_length=200, blank=True, default="")
    status = models.CharField(max_length=10, default="active")     # active | cancelled
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True, default="")
    created_by = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]


class PurchaseLine(models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name="lines")
    product_id = models.UUIDField()
    name = models.CharField(max_length=120)
    unit = models.CharField(max_length=8)
    qty_milli = models.BigIntegerField()
    cost_paise = models.BigIntegerField()          # per unit, as typed
    hsn = models.CharField(max_length=8, blank=True, default="")
    tax_bp = models.PositiveIntegerField(default=0)                       # GST rate on this line (5% = 500); 0 = none recorded
    tax_inclusive = models.BooleanField(default=True)                     # the typed cost already contains the GST
    tax_paise = models.BigIntegerField(default=0)                         # the GST on this line, inside total_paise
    total_paise = models.BigIntegerField()                                # what the line costs, GST included

    class Meta:
        ordering = ["id"]


class Counter(models.Model):
    key = models.CharField(max_length=20, primary_key=True)
    value = models.BigIntegerField(default=0)
