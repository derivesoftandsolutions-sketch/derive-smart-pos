from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("sales_returns", "0001_initial")]

    operations = [
        migrations.AddField(model_name="salesreturn", name="wallet_back_paise", field=models.BigIntegerField(default=0)),
        migrations.AddField(model_name="salesreturn", name="gift_back_paise", field=models.BigIntegerField(default=0)),
    ]
