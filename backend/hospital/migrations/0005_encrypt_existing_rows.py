"""Encrypt the rows that were saved before encryption, so an existing database keeps working.

Uses plain SQL: the models would try to decrypt the old plain values when loading them.
"""

from django.db import migrations

from hospital.crypto import blind_index, decrypt, encrypt

ENCRYPTED_COLUMNS = {
    "hospital_patient": ["national_id", "first_name", "last_name", "diagnosis"],
    "hospital_visit": ["notes"],
    "hospital_timelineevent": ["summary", "payload"],
}


def _rewrite(cursor, change):
    for table, columns in ENCRYPTED_COLUMNS.items():
        cursor.execute(f"SELECT id, {', '.join(columns)} FROM {table}")
        for row_id, *values in cursor.fetchall():
            new_values = [None if value is None else change(value) for value in values]
            assignments = ", ".join(f"{column} = %s" for column in columns)
            cursor.execute(f"UPDATE {table} SET {assignments} WHERE id = %s", [*new_values, row_id])


def encrypt_rows(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT id, national_id FROM hospital_patient")
        for patient_id, national_id in cursor.fetchall():
            cursor.execute(
                "UPDATE hospital_patient SET national_id_hash = %s WHERE id = %s",
                [blind_index(national_id), patient_id],
            )
        _rewrite(cursor, encrypt)


def decrypt_rows(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        _rewrite(cursor, decrypt)


class Migration(migrations.Migration):
    dependencies = [
        ("hospital", "0004_encrypt_sensitive_fields"),
    ]

    operations = [
        migrations.RunPython(encrypt_rows, decrypt_rows),
    ]
