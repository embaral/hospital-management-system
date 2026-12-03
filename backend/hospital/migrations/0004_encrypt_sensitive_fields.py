from django.db import migrations, models

import hospital.crypto


class Migration(migrations.Migration):
    """Columns that will hold ciphertext become text; national_id_hash is added (filled in 0005)."""

    dependencies = [
        ("hospital", "0003_patient_discharge"),
    ]

    operations = [
        migrations.RemoveConstraint(model_name="patient", name="unique_national_id_in_hospital"),
        migrations.AlterModelOptions(name="patient", options={}),
        migrations.AddField(
            model_name="patient",
            name="national_id_hash",
            field=models.CharField(default="", editable=False, max_length=64),
            preserve_default=False,
        ),
        migrations.AlterField(model_name="patient", name="national_id", field=hospital.crypto.EncryptedTextField()),
        migrations.AlterField(model_name="patient", name="first_name", field=hospital.crypto.EncryptedTextField()),
        migrations.AlterField(model_name="patient", name="last_name", field=hospital.crypto.EncryptedTextField()),
        migrations.AlterField(model_name="patient", name="diagnosis", field=hospital.crypto.EncryptedTextField()),
        migrations.AlterField(model_name="visit", name="notes", field=hospital.crypto.EncryptedTextField()),
        migrations.AlterField(model_name="timelineevent", name="summary", field=hospital.crypto.EncryptedTextField()),
        migrations.AlterField(
            model_name="timelineevent",
            name="payload",
            field=hospital.crypto.EncryptedJSONField(blank=True, default=dict),
        ),
    ]
