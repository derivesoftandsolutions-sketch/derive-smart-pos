from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("scales", "0001_scales")]

    operations = [
        migrations.CreateModel(
            name="Live",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, primary_key=True, serialize=False)),
                ("seq", models.BigIntegerField(default=0)),
                ("lines", models.JSONField(default=list)),
                ("port", models.CharField(blank=True, default="", max_length=60)),
                ("at", models.DateTimeField(blank=True, null=True)),
            ],
        ),
    ]
