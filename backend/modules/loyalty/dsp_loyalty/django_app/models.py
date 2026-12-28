import uuid

from django.db import models


class Member(models.Model):
    """One customer's points. The balance is always the sum of the customer's entries."""
    customer_id = models.UUIDField(primary_key=True)
    balance = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)


class Entry(models.Model):
    """One line of a customer's points account. Never edited or deleted; a mistake is corrected with a new entry."""
    id = models.BigAutoField(primary_key=True)
    customer_id = models.UUIDField(db_index=True)
    kind = models.CharField(max_length=14)                       # earn | redeem | earn_cancel | redeem_cancel | adjust
    points = models.IntegerField()                               # + gained, - used
    invoice_id = models.UUIDField(null=True, blank=True, db_index=True)
    ref = models.CharField(max_length=40, blank=True, default="")
    note = models.CharField(max_length=200, blank=True, default="")
    by = models.CharField(max_length=254, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=40)
