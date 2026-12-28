from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("gst", "0001_initial")]

    operations = [migrations.AlterField(model_name="setting", name="value", field=models.CharField(max_length=200))]
