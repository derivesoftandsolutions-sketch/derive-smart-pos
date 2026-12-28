"""Products get a brand and a tax rate from the masters module; the old plain GST percent becomes a link to the matching tax rate."""
import django.db.models.deletion
from django.db import migrations, models

from dsp_masters.core import format_rate, name_key


def link_tax(apps, schema_editor):
    Product, Tax = apps.get_model("catalog", "Product"), apps.get_model("masters", "Tax")
    for percent in Product.objects.values_list("gst_rate", flat=True).distinct():
        name = f"GST {format_rate(percent * 100)}%"
        tax, _ = Tax.objects.get_or_create(name_key=name_key(name), defaults={"name": name, "rate_bp": percent * 100})
        Product.objects.filter(gst_rate=percent).update(tax=tax)


def back(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    for p in Product.objects.select_related("tax"):
        Product.objects.filter(pk=p.pk).update(gst_rate=(p.tax.rate_bp // 100) if p.tax_id else 0)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial"), ("masters", "0002_seed_defaults")]
    operations = [
        migrations.AddField("product", "brand", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="masters.brand")),
        migrations.AddField("product", "tax", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="masters.tax")),
        migrations.RunPython(link_tax, back),
        migrations.RemoveField("product", "gst_rate"),
    ]
