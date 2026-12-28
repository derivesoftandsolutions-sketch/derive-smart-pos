import uuid

from django.db import models


class _Base(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    is_active = models.BooleanField(default=True)  # hidden, never deleted: old bills still point at these rows
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class Brand(_Base):
    name = models.CharField(max_length=80)
    name_key = models.CharField(max_length=80, unique=True)  # lower-cased: "Fortune" and "fortune" are one brand


class Unit(_Base):
    code = models.CharField(max_length=8, unique=True)  # what products store; cannot change after it is made
    name = models.CharField(max_length=80)
    decimals = models.PositiveSmallIntegerField(default=0)  # decimals a quantity of this unit may have


class Tax(_Base):
    name = models.CharField(max_length=80)
    name_key = models.CharField(max_length=80, unique=True)
    rate_bp = models.PositiveIntegerField(default=0)  # basis points: 5% = 500
    hsn = models.CharField(max_length=8, blank=True, default="")  # optional default HSN code for goods taxed at this rate


class Currency(_Base):
    code = models.CharField(max_length=3, unique=True)
    symbol = models.CharField(max_length=4)
    name = models.CharField(max_length=80)
    decimals = models.PositiveSmallIntegerField(default=2)
    is_default = models.BooleanField(default=False)  # exactly one active currency is the default
