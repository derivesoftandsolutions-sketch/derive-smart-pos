import uuid

from django.db import models


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=40)


class Batch(models.Model):
    """One pressing: seed taken out of stock, oil (and cake) put in. Never deleted: a wrong one is cancelled."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=20, unique=True)
    seed_product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    oil_product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    cake_product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    vendor_name = models.CharField(max_length=120, blank=True, default="")
    seed_milli = models.BigIntegerField()
    seed_cost_paise = models.BigIntegerField()        # what the seed cost in all
    oil_milli = models.BigIntegerField()
    cake_milli = models.BigIntegerField(default=0)
    cake_rate_paise = models.BigIntegerField(default=0)   # value of 1 kg of cake, taken off the oil's cost
    oil_unit_paise = models.BigIntegerField(default=0)    # cost of one unit of oil, worked out when saved
    note = models.CharField(max_length=200, blank=True, default="")
    state = models.CharField(max_length=10, default="active")   # active | cancelled
    actor_name = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class Counter(models.Model):
    """Running number of batches per day."""
    day = models.DateField(primary_key=True)
    last = models.PositiveIntegerField(default=0)
