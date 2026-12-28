from django.db import models


class ExpenseSheet(models.Model):
    """What the shop spends in one month. A month with no sheet uses the latest earlier one, so a change of rent never rewrites old months."""
    month = models.CharField(max_length=7, primary_key=True)   # YYYY-MM
    data = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.CharField(max_length=254, blank=True, default="")
