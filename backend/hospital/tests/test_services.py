"""Service layer: business rules, timeline events and audit logs."""

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from hospital.domain.exceptions import ConflictError, NotFoundError, ValidationError
from hospital.models import Patient, Prescription, User, Vitals, Ward
from hospital.services import MedicationService, PatientService, VitalsService

pytestmark = pytest.mark.django_db


@pytest.fixture
def ward():
    return Ward.objects.create(code="ER", name="Emergency")


@pytest.fixture
def doctor():
    return User.objects.create_user("doc", password="x", role="doctor")


@pytest.fixture
def nurse():
    return User.objects.create_user("nurse", password="x", role="nurse")


@pytest.fixture
def secretary():
    return User.objects.create_user("sec", password="x", role="secretary")


def patient_fields(ward, **overrides):
    return {
        "national_id": "123456782",
        "first_name": "Dana",
        "last_name": "Levi",
        "sex": "F",
        "birth_date": date(1990, 1, 1),
        "health_plan": "clalit",
        "ward": ward,
        "diagnosis": "Pneumonia",
        **overrides,
    }


@pytest.fixture
def patient(ward, secretary):
    return PatientService().create(secretary, **patient_fields(ward))


VITALS = {"heart_rate": 80, "bp_systolic": 120, "bp_diastolic": 80, "temperature_c": Decimal("37.0")}


# --- patients -----------------------------------------------------------------------
def test_create_patient_saves_cleaned_diagnosis(ward, secretary):
    patient = PatientService().create(secretary, **patient_fields(ward, diagnosis="  Pneumonia "))
    assert patient.diagnosis == "Pneumonia"


def test_names_get_a_capital_first_letter_and_keep_the_rest(ward, patient, secretary):
    created = PatientService().create(
        secretary, **patient_fields(ward, national_id="000000018", first_name="maya", last_name="mcDonald")
    )
    assert (created.first_name, created.last_name) == ("Maya", "McDonald")

    updated = PatientService().update(patient.id, secretary, last_name="de la Cruz")
    assert updated.last_name == "De la Cruz"


def test_duplicate_national_id_conflicts(patient, ward, secretary):
    with pytest.raises(ConflictError):
        PatientService().create(secretary, **patient_fields(ward, first_name="Other"))


def test_invalid_national_id_rejected(ward, secretary):
    with pytest.raises(ValidationError):
        PatientService().create(secretary, **patient_fields(ward, national_id="12345"))


def test_birth_date_in_future_rejected(ward, secretary):
    future = timezone.localdate() + timedelta(days=1)
    with pytest.raises(ValidationError):
        PatientService().create(secretary, **patient_fields(ward, birth_date=future))


def test_blank_diagnosis_rejected(ward, secretary):
    with pytest.raises(ValidationError):
        PatientService().create(secretary, **patient_fields(ward, diagnosis="   "))


def test_update_cannot_change_diagnosis(patient, secretary):
    with pytest.raises(ValidationError):
        PatientService().update(patient.id, secretary, diagnosis="Something else")


def test_moving_ward_is_recorded_in_timeline(patient, secretary):
    icu = Ward.objects.create(code="ICU", name="Intensive Care")
    PatientService().update(patient.id, secretary, ward=icu)
    assert patient.timeline.filter(event_type="ward_changed").exists()


def test_change_diagnosis_records_previous_value(patient, doctor):
    PatientService().change_diagnosis(patient.id, doctor, "  Sepsis ")
    patient.refresh_from_db()
    event = patient.timeline.get(event_type="diagnosis_changed")
    assert patient.diagnosis == "Sepsis"
    assert event.payload == {"previous": "Pneumonia", "current": "Sepsis"}


def test_discharge_hides_the_patient_but_keeps_their_records(patient, doctor, nurse, secretary):
    VitalsService().record(patient, nurse, **VITALS)
    MedicationService().prescribe(patient, doctor, drug_name="A", dose="1", route="PO", frequency="d")

    PatientService().discharge(patient.id, secretary)

    with pytest.raises(NotFoundError):
        PatientService().get(patient.id)
    assert patient.id not in [p.id for g in PatientService().overview_by_ward() for p in g.patients]
    patient.refresh_from_db()
    assert patient.discharged_at is not None and patient.discharged_by == secretary
    assert Vitals.objects.filter(patient=patient).exists()
    assert Prescription.objects.filter(patient=patient).exists()
    assert patient.timeline.filter(event_type="discharged").exists()


def test_discharged_patient_can_be_admitted_again_as_a_new_record(patient, ward, secretary):
    PatientService().discharge(patient.id, secretary)
    again = PatientService().create(secretary, **patient_fields(ward))
    assert again.id != patient.id


def test_no_medication_can_be_given_after_discharge(patient, doctor, nurse, secretary):
    prescription = MedicationService().prescribe(
        patient, doctor, drug_name="A", dose="1", route="PO", frequency="d"
    )
    PatientService().discharge(patient.id, secretary)
    with pytest.raises(NotFoundError):
        MedicationService().administer(prescription.id, nurse)


def test_purge_deletes_only_patients_past_the_retention_period(ward, secretary, nurse):
    old = PatientService().create(secretary, **patient_fields(ward))
    VitalsService().record(old, nurse, **VITALS)
    recent = PatientService().create(secretary, **patient_fields(ward, national_id="111111118"))
    PatientService().discharge(old.id, secretary)
    PatientService().discharge(recent.id, secretary)
    Patient.objects.filter(pk=old.pk).update(discharged_at=timezone.now() - timedelta(days=400))

    call_command("purge_discharged", older_than_days=365, stdout=StringIO())

    assert list(Patient.objects.values_list("id", flat=True)) == [recent.id]
    assert not Vitals.objects.filter(patient_id=old.id).exists()


def test_get_missing_patient_raises_not_found():
    with pytest.raises(NotFoundError):
        PatientService().get(999)


def test_overview_includes_empty_wards(patient):
    Ward.objects.create(code="PED", name="Pediatrics")
    groups = {g.ward.code: len(g.patients) for g in PatientService().overview_by_ward()}
    assert groups == {"ER": 1, "PED": 0}


# --- vitals -------------------------------------------------------------------------
def test_latest_vitals_uses_measurement_time_not_entry_order(patient, nurse):
    service = VitalsService()
    newer = service.record(patient, nurse, **VITALS, recorded_at=timezone.now() - timedelta(hours=1))
    service.record(patient, nurse, **VITALS, recorded_at=timezone.now() - timedelta(hours=5))
    assert service.latest(patient) == newer


# --- medications --------------------------------------------------------------------
def test_administer_creates_record_timeline_event_and_audit_log(
    patient, doctor, nurse, caplog, django_capture_on_commit_callbacks
):
    service = MedicationService()
    prescription = service.prescribe(
        patient, doctor, drug_name="Ceftriaxone", dose="1 g", route="IV", frequency="daily"
    )
    with caplog.at_level("INFO", logger="hospital.audit"):
        with django_capture_on_commit_callbacks(execute=True):
            administration = service.administer(prescription.id, nurse)

    assert administration.given_by == nurse
    assert patient.timeline.filter(event_type="medication_given").exists()
    record = next(r for r in caplog.records if r.getMessage() == "medication.administered")
    assert record.administration_id == administration.id


def test_prescribe_audit_log_has_ids_but_no_medication_details(
    patient, doctor, caplog, django_capture_on_commit_callbacks
):
    with caplog.at_level("INFO", logger="hospital.audit"):
        with django_capture_on_commit_callbacks(execute=True):
            prescription = MedicationService().prescribe(
                patient, doctor, drug_name="Ceftriaxone", dose="1 g", route="IV", frequency="daily"
            )

    record = next(r for r in caplog.records if r.getMessage() == "medication.prescribed")
    assert record.prescription_id == prescription.id
    # the drug and dose are health data: they stay in the database, not in the logs
    assert not hasattr(record, "drug_name") and not hasattr(record, "dose")


def test_timeline_is_newest_first_with_stable_order(patient, nurse):
    same_time = timezone.now() - timedelta(minutes=5)
    first = VitalsService().record(patient, nurse, **VITALS, recorded_at=same_time)
    second = VitalsService().record(patient, nurse, **VITALS, recorded_at=same_time)
    events = PatientService().timeline_for(patient.id)
    vitals_ids = [e.payload["vitals_id"] for e in events if e.event_type == "vitals_recorded"]
    assert vitals_ids == [second.id, first.id]


def test_timeline_limit_is_clamped(patient, nurse):
    for _ in range(3):
        VitalsService().record(patient, nurse, **VITALS)
    assert len(PatientService().timeline_for(patient.id, limit=-5)) == 1
    assert len(PatientService().timeline_for(patient.id, limit=2)) == 2
