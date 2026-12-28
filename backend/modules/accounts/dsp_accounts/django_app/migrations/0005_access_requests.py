from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_email_codes")]
    operations = [migrations.AddField("User", "access_requested", models.BooleanField(default=False))]
