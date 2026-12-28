from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("sales", "0007_loyalty")]

    operations = [
        migrations.AddField(model_name="invoice", name="customer_gstin", field=models.CharField(blank=True, default="", max_length=15)),
        migrations.AddField(model_name="invoice", name="place_of_supply", field=models.CharField(blank=True, default="", max_length=2)),
    ]
