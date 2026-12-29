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


class Material(models.Model):
    """A bottle, can or other packing item kept in stock by the piece. Hidden, never deleted."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=10, default="bottle")      # bottle | can | other
    size_label = models.CharField(max_length=30, blank=True, default="")
    maker = models.CharField(max_length=120, blank=True, default="")
    stock = models.BigIntegerField(default=0)
    alert_at = models.BigIntegerField(default=0)                   # a warning when stock falls to this
    unit_cost_paise = models.BigIntegerField(default=0)            # price of one piece, from the last purchase
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]


class MaterialMove(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="moves")
    delta = models.BigIntegerField()
    reason = models.CharField(max_length=12)    # bought | filled | unfilled | adjusted
    note = models.CharField(max_length=200, blank=True, default="")
    after = models.BigIntegerField()
    actor_name = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Variant(models.Model):
    """A pack size of an oil: which bulk oil, which sellable pack product, which bottle, and the charges added to each pack."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    label = models.CharField(max_length=60)
    oil_product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    pack_product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    size_milli = models.BigIntegerField()               # oil in one pack, in milli-units of the oil's unit
    packing_paise = models.BigIntegerField(default=0)
    labour_paise = models.BigIntegerField(default=0)
    electricity_paise = models.BigIntegerField(default=0)
    other_paise = models.BigIntegerField(default=0)
    margin_bp = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["label"]


class Fill(models.Model):
    """Packs filled from bulk oil. Never deleted: a wrong one is cancelled."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=20, unique=True)
    variant = models.ForeignKey(Variant, on_delete=models.PROTECT, related_name="fills")
    batch = models.ForeignKey(Batch, null=True, blank=True, on_delete=models.PROTECT, related_name="fills")
    packs = models.PositiveIntegerField()
    bulk_milli = models.BigIntegerField()
    oil_unit_paise = models.BigIntegerField()
    pack_cost_paise = models.BigIntegerField()
    state = models.CharField(max_length=10, default="active")
    actor_name = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class ExpellerRate(models.Model):
    """What the mill charges to press 1 kg of a customer's seed. The service product (optional) is what the till bills."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    seed_product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    rate_paise = models.BigIntegerField()
    service_product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["seed_product__name"]


class JobWork(models.Model):
    """A customer's own seed pressed for a charge. The seed is not the shop's stock, so no stock moves. Never deleted."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=20, unique=True)
    customer_name = models.CharField(max_length=120)
    customer_phone = models.CharField(max_length=20, blank=True, default="")
    seed_product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    seed_milli = models.BigIntegerField()
    oil_milli = models.BigIntegerField(null=True, blank=True)
    cake_milli = models.BigIntegerField(null=True, blank=True)
    rate_paise = models.BigIntegerField(default=0)
    charge_paise = models.BigIntegerField(default=0)
    state = models.CharField(max_length=10, default="received")   # received | pressed | delivered | cancelled
    bill_ref = models.CharField(max_length=40, blank=True, default="")
    note = models.CharField(max_length=200, blank=True, default="")
    actor_name = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    pressed_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class BoardPrice(models.Model):
    """Today's rate of a bulk oil per unit (litre or kg). Every change is a new row, so the history is kept."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="+")
    price_paise = models.BigIntegerField()
    actor_name = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
