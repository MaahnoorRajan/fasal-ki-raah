from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("fasal", "0004_marketprice"),
    ]

    operations = [
        migrations.AlterField(
            model_name="drivertrip",
            name="spare_kg",
            field=models.DecimalField(decimal_places=1, max_digits=7),
        ),
    ]
