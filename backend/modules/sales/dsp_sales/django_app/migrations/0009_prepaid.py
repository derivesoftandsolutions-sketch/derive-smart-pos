from django.db import migrations, models


def backfill(apps, schema_editor):
    """Bills paid fully from store credit before this field existed: the whole total came from the credit."""
    apps.get_model("sales", "Invoice").objects.filter(pay_method="wallet", wallet_paise=0).update(wallet_paise=models.F("total_paise"))


class Migration(migrations.Migration):

    dependencies = [("sales", "0008_gst")]

    operations = [
        migrations.AddField(model_name="invoice", name="wallet_paise", field=models.BigIntegerField(default=0)),
        migrations.AddField(model_name="invoice", name="gift_paise", field=models.BigIntegerField(default=0)),
        migrations.AddField(model_name="invoice", name="gift_code", field=models.CharField(blank=True, default="", max_length=24)),
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
