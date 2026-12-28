import uuid

from django.db import models
from django.utils import timezone


class Shift(models.Model):
    """One turn at the till. Never edited after it is closed and never deleted."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.CharField(max_length=40, db_index=True)
    user_name = models.CharField(max_length=254, blank=True, default="")
    status = models.CharField(max_length=8, default="open")          # open | closed
    opening_paise = models.BigIntegerField()                          # the float the drawer started with
    opened_at = models.DateTimeField(default=timezone.now, db_index=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    expected_paise = models.BigIntegerField(null=True, blank=True)    # filled at close
    counted_paise = models.BigIntegerField(null=True, blank=True)
    difference_paise = models.BigIntegerField(null=True, blank=True)
    close_note = models.CharField(max_length=200, blank=True, default="")
    figures = models.JSONField(default=dict)                          # the day's figures, frozen when the shift closes
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-opened_at"]
        constraints = [models.UniqueConstraint(fields=["user_id"], condition=models.Q(status="open"), name="one_open_shift_per_person")]


class CashMove(models.Model):
    """Cash put into or taken out of the drawer that is not a sale (change float added, cash paid for a small expense, cash taken to the bank)."""
    shift = models.ForeignKey(Shift, on_delete=models.PROTECT, related_name="moves")
    kind = models.CharField(max_length=3)                             # in | out
    amount_paise = models.BigIntegerField()
    reason = models.CharField(max_length=200)
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["at", "id"]


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=40)
