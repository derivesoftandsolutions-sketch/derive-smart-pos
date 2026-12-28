import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Message",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("sender_id", models.UUIDField(db_index=True)),
                ("recipient_id", models.UUIDField(db_index=True)),
                ("body", models.CharField(blank=True, default="", max_length=1000)),
                ("image_path", models.CharField(blank=True, default="", max_length=200)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
            ],
            options={"ordering": ["created_at"], "indexes": [models.Index(fields=["recipient_id", "read_at"], name="dsp_message_recipie_f4bed3_idx")]},
        ),
    ]
