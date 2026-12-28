from django.db import models


class StoreProfile(models.Model):
    """The shop's details for the bill. One row only (id 1), made when first saved."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    name = models.CharField(max_length=80, blank=True, default="")
    code_prefix = models.CharField(max_length=6, blank=True, default="")  # letters that start product codes and bill numbers, like RS
    address = models.CharField(max_length=300, blank=True, default="")
    city = models.CharField(max_length=60, blank=True, default="")
    state_code = models.CharField(max_length=2, blank=True, default="")
    pincode = models.CharField(max_length=6, blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    email = models.CharField(max_length=120, blank=True, default="")
    gstin = models.CharField(max_length=15, blank=True, default="")
    upi_id = models.CharField(max_length=60, blank=True, default="")
    business_type = models.CharField(max_length=12, default="reseller")  # reseller buys goods to sell; manufacturer makes them (production cost)
    footer = models.CharField(max_length=200, blank=True, default="")   # a line at the bottom of every bill
    terms = models.TextField(max_length=2000, blank=True, default="")   # terms and conditions printed on the bill
    updated_at = models.DateTimeField(auto_now=True)


class PosOption(models.Model):
    """The shop's own on/off choices for the billing screen. The plan (licence) can still lock a feature off."""
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=10)
