import uuid

from django.db import models


class Counter(models.Model):
    """One billing place (a phone, tablet or monitor). The owner makes a link; the device opens it once and is then paired to this counter."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.PositiveSmallIntegerField(unique=True)
    name = models.CharField(max_length=40)
    daily = models.BooleanField(default=False)          # keep the device paired every day, no new link each morning
    is_active = models.BooleanField(default=True)        # switched off = nobody can bill from it
    link_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)   # only the hash of the link's secret is stored
    link_base = models.CharField(max_length=200, blank=True, default="")   # the address the link was made with (so a changed network address can be noticed)
    link_token = models.CharField(max_length=100, blank=True, default="")   # the link secret, kept only while the link is unused so the owner can show its QR again; cleared the moment a device uses it
    link_expires_at = models.DateTimeField(null=True, blank=True)
    device_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)  # the paired device's secret (a cookie on that device), hashed
    device_label = models.CharField(max_length=80, blank=True, default="")
    paired_at = models.DateTimeField(null=True, blank=True)
    paired_until = models.DateTimeField(null=True, blank=True)   # empty = no end (daily use)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    cashier_id = models.CharField(max_length=40, blank=True, default="")
    cashier_name = models.CharField(max_length=254, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["number"]


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=200)
