import uuid

from django.db import models


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=40)


class Card(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=24, unique=True)
    initial_paise = models.BigIntegerField()
    balance_paise = models.BigIntegerField()                    # always the sum of the entries; never below zero
    status = models.CharField(max_length=8, default="active")   # active | void (hidden, never deleted)
    expires_on = models.DateField(null=True, blank=True)
    buyer_name = models.CharField(max_length=80, blank=True, default="")
    buyer_phone = models.CharField(max_length=20, blank=True, default="")
    note = models.CharField(max_length=200, blank=True, default="")
    issued_by = models.CharField(max_length=254, blank=True, default="")
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-issued_at"]


class Entry(models.Model):
    """One line of a card's history. Never edited or deleted; a mistake is corrected with a new line."""
    id = models.BigAutoField(primary_key=True)
    card = models.ForeignKey(Card, on_delete=models.PROTECT, related_name="entries")
    kind = models.CharField(max_length=10)                      # issue | use | restore | give_back | adjust | void
    amount_paise = models.BigIntegerField()                     # + adds to the balance, - takes from it
    method = models.CharField(max_length=8, blank=True, default="")   # issue: how it was paid; void: how the money went back (empty = not refunded)
    invoice_id = models.UUIDField(null=True, blank=True, db_index=True)
    ref = models.CharField(max_length=40, blank=True, default="")
    note = models.CharField(max_length=200, blank=True, default="")
    by = models.CharField(max_length=254, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
