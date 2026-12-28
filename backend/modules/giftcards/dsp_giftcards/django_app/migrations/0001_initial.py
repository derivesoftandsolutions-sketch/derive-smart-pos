import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(name="Setting", fields=[("key", models.CharField(max_length=40, primary_key=True, serialize=False)), ("value", models.CharField(max_length=40))]),
        migrations.CreateModel(
            name="Card",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=24, unique=True)),
                ("initial_paise", models.BigIntegerField()),
                ("balance_paise", models.BigIntegerField()),
                ("status", models.CharField(default="active", max_length=8)),
                ("expires_on", models.DateField(blank=True, null=True)),
                ("buyer_name", models.CharField(blank=True, default="", max_length=80)),
                ("buyer_phone", models.CharField(blank=True, default="", max_length=20)),
                ("note", models.CharField(blank=True, default="", max_length=200)),
                ("issued_by", models.CharField(blank=True, default="", max_length=254)),
                ("issued_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["-issued_at"]},
        ),
        migrations.CreateModel(
            name="Entry",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("kind", models.CharField(max_length=10)),
                ("amount_paise", models.BigIntegerField()),
                ("method", models.CharField(blank=True, default="", max_length=8)),
                ("invoice_id", models.UUIDField(blank=True, db_index=True, null=True)),
                ("ref", models.CharField(blank=True, default="", max_length=40)),
                ("note", models.CharField(blank=True, default="", max_length=200)),
                ("by", models.CharField(blank=True, default="", max_length=254)),
                ("at", models.DateTimeField(auto_now_add=True)),
                ("card", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="entries", to="giftcards.card")),
            ],
            options={"ordering": ["-id"]},
        ),
    ]
