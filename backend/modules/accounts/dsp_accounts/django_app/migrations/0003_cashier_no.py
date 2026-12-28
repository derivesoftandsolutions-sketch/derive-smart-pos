from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0002_email_sign_in")]
    operations = [migrations.AddField("User", "cashier_no", models.PositiveIntegerField(null=True, blank=True, unique=True))]
