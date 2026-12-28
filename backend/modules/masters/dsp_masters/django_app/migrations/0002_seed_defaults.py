"""A new shop starts with the usual units, GST slabs and the rupee. All of it can be changed or hidden on the screens."""
from django.db import migrations

from dsp_masters.core import DEFAULT_CURRENCY, DEFAULT_TAX_RATES, DEFAULT_UNITS, format_rate, name_key


def seed(apps, schema_editor):
    Unit, Tax, Currency = apps.get_model("masters", "Unit"), apps.get_model("masters", "Tax"), apps.get_model("masters", "Currency")
    for code, name, decimals in DEFAULT_UNITS:
        Unit.objects.get_or_create(code=code, defaults={"name": name, "decimals": decimals})
    for rate in DEFAULT_TAX_RATES:
        name = f"GST {format_rate(rate * 100)}%"
        Tax.objects.get_or_create(name_key=name_key(name), defaults={"name": name, "rate_bp": rate * 100})
    if not Currency.objects.exists():
        Currency.objects.create(is_default=True, **DEFAULT_CURRENCY)


class Migration(migrations.Migration):
    dependencies = [("masters", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
