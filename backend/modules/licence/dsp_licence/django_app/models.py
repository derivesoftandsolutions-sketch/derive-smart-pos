from django.db import models


class State(models.Model):
    """One row: this installation's activation and the last signed licence it received."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    install_id = models.CharField(max_length=40)
    activation_key = models.CharField(max_length=20, blank=True, default="")
    shop_id = models.CharField(max_length=40, blank=True, default="")
    payload = models.TextField(blank=True, default="")
    signature = models.TextField(blank=True, default="")
    last_try_at = models.DateTimeField(null=True, blank=True)
    last_ok_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=200, blank=True, default="")


class Notice(models.Model):
    remote_id = models.IntegerField(unique=True)
    title = models.CharField(max_length=80)
    body = models.TextField()
    kind = models.CharField(max_length=12, default="info")
    created_at = models.DateTimeField()
    expires_on = models.DateField(null=True, blank=True)
    gone = models.BooleanField(default=False)                  # the developer took it back
    read_at = models.DateTimeField(null=True, blank=True)
    read_sent = models.BooleanField(default=False)             # the developer's server knows it was read
