from django.db import migrations, models


def make_emails(apps, schema_editor):
    """Older test data used plain names. Keep every person able to sign in: 'joseph' becomes 'joseph@local.invalid'."""
    User = apps.get_model("accounts", "User")
    for user in User.objects.exclude(email__contains="@"):
        user.email = f"{user.email}@local.invalid"
        user.save(update_fields=["email"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]

    operations = [
        migrations.RenameField("User", "username", "email"),
        migrations.AlterField("User", "email", models.CharField(max_length=254, unique=True)),
        migrations.RunPython(make_emails, migrations.RunPython.noop),
    ]
