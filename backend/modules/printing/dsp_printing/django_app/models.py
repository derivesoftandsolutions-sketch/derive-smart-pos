from django.db import models


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=120)


class PrintLog(models.Model):
    """Every print attempt. A bill printed before is marked DUPLICATE COPY when printed again."""
    id = models.BigAutoField(primary_key=True)
    kind = models.CharField(max_length=10)        # receipt | test | drawer
    invoice_id = models.CharField(max_length=40, blank=True, default="")
    number = models.CharField(max_length=16, blank=True, default="")
    ok = models.BooleanField()
    message = models.CharField(max_length=300, blank=True, default="")
    by = models.CharField(max_length=254, blank=True, default="")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
