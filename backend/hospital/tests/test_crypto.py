"""Encrypted columns: the database holds ciphertext, the app sees plain values."""

import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from django.db import IntegrityError, connection

from hospital.crypto import blind_index
from hospital.models import Patient, User, Ward
from hospital.services import PatientService

pytestmark = pytest.mark.django_db


@pytest.fixture
def patient():
    ward = Ward.objects.create(code="ER", name="Emergency")
    secretary = User.objects.create_user("sec", password="x", role="secretary")
    return PatientService().create(
        secretary,
        national_id="123456782",
        first_name="Dana",
        last_name="Levi",
        sex="F",
        birth_date=date(1990, 1, 1),
        health_plan="clalit",
        ward=ward,
        diagnosis="Pneumonia",
    )


def raw_row(table: str, columns: str, row_id: int) -> tuple:
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {columns} FROM {table} WHERE id = %s", [row_id])
        return cursor.fetchone()


def test_database_stores_ciphertext_and_the_app_reads_plain_values(patient):
    stored = raw_row("hospital_patient", "national_id, first_name, last_name, diagnosis", patient.id)
    assert not set(stored) & {"123456782", "Dana", "Levi", "Pneumonia"}

    loaded = Patient.objects.get(pk=patient.pk)
    assert (loaded.national_id, loaded.first_name, loaded.diagnosis) == ("123456782", "Dana", "Pneumonia")


def test_timeline_text_is_encrypted_too(patient):
    event = patient.timeline.create(summary="Diagnosis changed to: Sepsis", payload={"current": "Sepsis"})
    summary, payload = raw_row("hospital_timelineevent", "summary, payload", event.id)
    assert "Sepsis" not in summary and "Sepsis" not in payload
    assert patient.timeline.get(pk=event.pk).payload == {"current": "Sepsis"}


def test_database_rejects_a_second_patient_in_the_hospital_with_the_same_national_id(patient):
    # the service answers 409 before this; the database rule is the safety net
    with pytest.raises(IntegrityError):
        Patient.objects.create(
            national_id="123456782",
            national_id_hash=blind_index("123456782"),
            first_name="Other",
            last_name="Person",
            sex="M",
            birth_date=date(1980, 1, 1),
            health_plan="clalit",
            ward=patient.ward,
            diagnosis="X",
        )


def test_app_refuses_to_start_without_encryption_keys_outside_debug():
    env = {
        **os.environ,
        "DJANGO_DEBUG": "false",
        "DJANGO_SECRET_KEY": "a-real-secret-for-this-test",
        "FIELD_ENCRYPTION_KEYS": "",
        "BLIND_INDEX_KEY": "",
    }
    result = subprocess.run(
        [sys.executable, "manage.py", "check"],
        cwd=Path(__file__).resolve().parents[2],
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "FIELD_ENCRYPTION_KEYS" in result.stderr
