from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("purchases", "0002_kind")]

    operations = [
        migrations.AddField(model_name="purchase", name="supplier_gstin", field=models.CharField(blank=True, default="", max_length=15)),
        migrations.AddField(model_name="purchase", name="supply_state", field=models.CharField(blank=True, default="", max_length=2)),
        migrations.AddField(model_name="purchaseline", name="hsn", field=models.CharField(blank=True, default="", max_length=8)),
        migrations.AddField(model_name="purchaseline", name="tax_bp", field=models.PositiveIntegerField(default=0)),
        migrations.AddField(model_name="purchaseline", name="tax_inclusive", field=models.BooleanField(default=True)),
        migrations.AddField(model_name="purchaseline", name="tax_paise", field=models.BigIntegerField(default=0)),
    ]
