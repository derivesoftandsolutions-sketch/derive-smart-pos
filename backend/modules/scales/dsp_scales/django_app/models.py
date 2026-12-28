from django.db import models


class Setting(models.Model):
    key = models.CharField(max_length=40, primary_key=True)
    value = models.CharField(max_length=600)


class Live(models.Model):
    """The latest lines a helper program sent from the scale (one row). Billing screens on tablets and phones pick them up from here."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    seq = models.BigIntegerField(default=0)
    lines = models.JSONField(default=list)        # [{"seq": 12, "text": "ST,GS,  1.250 kg"}], newest last
    port = models.CharField(max_length=60, blank=True, default="")
    at = models.DateTimeField(null=True, blank=True)
