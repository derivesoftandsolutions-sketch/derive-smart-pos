from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("customers", "0002_customer_email")]

    operations = [
        migrations.AddField(model_name="customer", name="gstin", field=models.CharField(blank=True, default="", max_length=15)),
        migrations.AddField(model_name="customer", name="state_code", field=models.CharField(blank=True, default="", max_length=2)),
    ]
