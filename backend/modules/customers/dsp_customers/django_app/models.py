import uuid

from django.db import models


class Customer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    phone = models.CharField(max_length=10, blank=True, default="", db_index=True)
    email = models.CharField(max_length=120, blank=True, default="", db_index=True)
    address = models.CharField(max_length=200, blank=True, default="")
    note = models.CharField(max_length=200, blank=True, default="")
    gstin = models.CharField(max_length=15, blank=True, default="")          # a registered business: its bills are B2B
    state_code = models.CharField(max_length=2, blank=True, default="")      # where the customer is (GST state code); empty = same state as the shop
    credit_limit_paise = models.BigIntegerField(default=0)       # 0 = no limit
    balance_paise = models.BigIntegerField(default=0)            # what the customer owes (negative = paid in advance); always the sum of the entries
    is_active = models.BooleanField(default=True)                # hidden, never deleted
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]


class CreditEntry(models.Model):
    """One line of a customer's account. Entries are never edited or deleted; a mistake is corrected with a new entry."""
    id = models.BigAutoField(primary_key=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="entries")
    kind = models.CharField(max_length=12)                       # sale | sale_cancel | sale_return | payment | adjust
    amount_paise = models.BigIntegerField()                      # + the customer owes more, - the customer paid or was forgiven
    method = models.CharField(max_length=8, blank=True, default="")
    invoice_id = models.UUIDField(null=True, blank=True)
    ref = models.CharField(max_length=40, blank=True, default="")  # the bill number
    note = models.CharField(max_length=200, blank=True, default="")
    by = models.CharField(max_length=254, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
