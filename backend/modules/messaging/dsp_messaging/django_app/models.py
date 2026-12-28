import uuid

from django.db import models


class Channel(models.Model):
    """One row per channel (whatsapp, telegram) for this shop. `secret` is the encrypted token(s); `config` holds only non-secret values."""
    channel = models.CharField(max_length=10, primary_key=True)
    config = models.JSONField(default=dict)
    secret = models.TextField(blank=True, default="")          # encrypted (see vault.py); never sent to the browser or the log
    connected = models.BooleanField(default=False)             # the last check and test message worked
    paused = models.BooleanField(default=False)                # the shop stopped it; credentials stay saved
    problem = models.CharField(max_length=200, blank=True, default="")
    problem_ref = models.CharField(max_length=20, blank=True, default="")
    checked_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class Optin(models.Model):
    """A customer who agreed to get messages. Offers and discounts go only to these people; a bill goes to the number on the bill."""
    phone = models.CharField(max_length=20, unique=True)       # digits with country code
    name = models.CharField(max_length=80, blank=True, default="")
    whatsapp = models.BooleanField(default=False)
    whatsapp_by = models.CharField(max_length=254, blank=True, default="")   # who recorded the customer's agreement
    whatsapp_at = models.DateTimeField(null=True, blank=True)
    telegram_chat = models.CharField(max_length=24, blank=True, default="")
    telegram = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)


class LinkCode(models.Model):
    """A one-time code a person sends to the shop's Telegram bot to link their chat."""
    code = models.CharField(max_length=10, primary_key=True)
    kind = models.CharField(max_length=8)                      # owner | customer
    phone = models.CharField(max_length=20, blank=True, default="")
    name = models.CharField(max_length=80, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class SendLog(models.Model):
    """What was sent and whether it worked. Never the text, never the whole number, never a token. Newest 500 kept."""
    id = models.BigAutoField(primary_key=True)
    at = models.DateTimeField(auto_now_add=True)
    channel = models.CharField(max_length=10)
    kind = models.CharField(max_length=10)                     # test | invoice | offer
    to_masked = models.CharField(max_length=12, blank=True, default="")
    ok = models.BooleanField(default=True)
    code = models.CharField(max_length=20, blank=True, default="")
    ref = models.CharField(max_length=20, blank=True, default="")
    error = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        ordering = ["-id"]


class Ticket(models.Model):
    """A help or paid-setup request from the shop to us."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=8)                      # help | setup
    channel = models.CharField(max_length=10, blank=True, default="")
    shop = models.CharField(max_length=120, blank=True, default="")
    contact_name = models.CharField(max_length=80)
    contact_phone = models.CharField(max_length=20, blank=True, default="")
    contact_email = models.CharField(max_length=254, blank=True, default="")
    notes = models.CharField(max_length=1000, blank=True, default="")
    diagnostics = models.JSONField(default=dict)               # only what the shop agreed to send; never secrets
    status = models.CharField(max_length=10, default="new")    # new | working | done
    emailed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class Reminder(models.Model):
    """When a customer was last reminded about money owed, so nobody is nagged twice in a day."""
    id = models.BigAutoField(primary_key=True)
    phone = models.CharField(max_length=20, db_index=True)
    channel = models.CharField(max_length=10)
    at = models.DateTimeField(auto_now_add=True)
