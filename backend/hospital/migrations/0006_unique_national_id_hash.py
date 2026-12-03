from django.db import migrations, models


class Migration(migrations.Migration):
    """The national ID stays unique among patients in the hospital, now checked on its hash."""

    dependencies = [
        ("hospital", "0005_encrypt_existing_rows"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="patient",
            constraint=models.UniqueConstraint(
                condition=models.Q(("discharged_at__isnull", True)),
                fields=("national_id_hash",),
                name="unique_national_id_in_hospital",
            ),
        ),
    ]
