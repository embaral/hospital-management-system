"""Business logic. Views call these services; services use the data access classes."""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from hospital.data_access import (
    PatientData,
    PrescriptionData,
    TimelineData,
    VisitData,
    VitalsData,
    WardData,
)
from hospital.domain.exceptions import ConflictError, NotFoundError, ValidationError
from hospital.domain.validators import is_valid_national_id, vitals_errors
from hospital.models import Patient, Prescription, TimelineEvent, User, Vitals, Ward

audit = logging.getLogger("hospital.audit")

EventType = TimelineEvent.EventType


def _capitalize(name: str) -> str:
    # only the first letter, the rest stays as typed: "mcDonald" -> "McDonald"
    return name[:1].upper() + name[1:]


def _audit_after_commit(event: str, **fields) -> None:
    # log only if the transaction actually committed
    transaction.on_commit(lambda: audit.info(event, extra=fields))


@dataclass
class WardGroup:
    ward: Ward
    patients: list[Patient]


class PatientService:
    def __init__(self, patients=None, wards=None, timeline=None):
        self.patients = patients or PatientData()
        self.wards = wards or WardData()
        self.timeline = timeline or TimelineData()

    def overview_by_ward(self) -> list[WardGroup]:
        groups = {ward.id: WardGroup(ward=ward, patients=[]) for ward in self.wards.list()}
        # sorted here, not in the database: names are encrypted there
        patients = sorted(self.patients.list_overview(), key=lambda p: (p.last_name, p.first_name))
        for patient in patients:
            groups[patient.ward_id].patients.append(patient)
        return list(groups.values())

    def get(self, patient_id: int) -> Patient:
        patient = self.patients.get(patient_id)
        if patient is None:
            raise NotFoundError(f"Patient {patient_id} not found")
        return patient

    def timeline_for(self, patient_id: int, limit: int = 50) -> list[TimelineEvent]:
        return self.timeline.for_patient(self.get(patient_id), limit=max(1, min(limit, 200)))

    @transaction.atomic
    def create(self, actor: User, *, diagnosis: str, **fields) -> Patient:
        self._check_national_id(fields["national_id"])
        self._check_birth_date(fields["birth_date"])
        for name in ("first_name", "last_name"):
            fields[name] = _capitalize(fields[name])
        patient = self.patients.create(diagnosis=self._clean_diagnosis(diagnosis), **fields)
        _audit_after_commit("patient.created", patient_id=patient.id)
        return patient

    @transaction.atomic
    def update(self, patient_id: int, actor: User, **changes) -> Patient:
        if "diagnosis" in changes:
            raise ValidationError("Use the diagnosis endpoint to change the diagnosis")
        patient = self.get(patient_id)
        if "national_id" in changes:
            self._check_national_id(changes["national_id"], exclude_id=patient.id)
        if "birth_date" in changes:
            self._check_birth_date(changes["birth_date"])
        for name in ("first_name", "last_name"):
            if name in changes:
                changes[name] = _capitalize(changes[name])

        old_ward = patient.ward
        for field, value in changes.items():
            setattr(patient, field, value)
        self.patients.save(patient, changes.keys())

        # only a move between wards goes on the timeline; other edits are corrections
        if "ward" in changes and patient.ward.id != old_ward.id:
            self.timeline.add(
                patient=patient,
                event_type=EventType.WARD_CHANGED,
                actor=actor,
                summary=f"Moved from {old_ward.name} to {patient.ward.name}",
            )
        _audit_after_commit("patient.updated", patient_id=patient.id, fields=sorted(changes))
        return patient

    @transaction.atomic
    def discharge(self, patient_id: int, actor: User) -> None:
        """What "delete" means here: the patient leaves the app, their records stay."""
        patient = self.get(patient_id)
        patient.discharged_at = timezone.now()
        patient.discharged_by = actor
        self.patients.save(patient, ["discharged_at", "discharged_by"])
        self.timeline.add(
            patient=patient,
            event_type=EventType.DISCHARGED,
            actor=actor,
            summary=f"Discharged from {patient.ward.name}",
        )
        _audit_after_commit("patient.discharged", patient_id=patient_id)

    @transaction.atomic
    def purge_discharged(self, older_than_days: int) -> int:
        """End of the retention period: delete for good the patients discharged before it."""
        if older_than_days < 1:
            raise ValidationError("older_than_days must be at least 1")
        cutoff = timezone.now() - timedelta(days=older_than_days)
        purged_ids = self.patients.purge_discharged_before(cutoff)
        for patient_id in purged_ids:
            _audit_after_commit("patient.purged", patient_id=patient_id)
        return len(purged_ids)

    @transaction.atomic
    def change_diagnosis(self, patient_id: int, actor: User, diagnosis: str) -> Patient:
        patient = self.get(patient_id)
        diagnosis = self._clean_diagnosis(diagnosis)
        if diagnosis == patient.diagnosis:
            return patient
        previous = patient.diagnosis
        patient.diagnosis = diagnosis
        self.patients.save(patient, ["diagnosis"])
        self.timeline.add(
            patient=patient,
            event_type=EventType.DIAGNOSIS_CHANGED,
            actor=actor,
            summary=f"Diagnosis changed to: {diagnosis}",
            payload={"previous": previous, "current": diagnosis},
        )
        # no diagnosis text in the logs (medical data)
        _audit_after_commit("diagnosis.changed", patient_id=patient.id)
        return patient

    def _check_national_id(self, national_id: str, exclude_id: int | None = None) -> None:
        if not is_valid_national_id(national_id):
            raise ValidationError("national_id must be exactly 9 digits")
        if self.patients.national_id_taken(national_id, exclude_id=exclude_id):
            raise ConflictError("A patient with this national_id already exists")

    @staticmethod
    def _check_birth_date(birth_date) -> None:
        if birth_date > timezone.localdate():
            raise ValidationError("birth_date cannot be in the future")

    @staticmethod
    def _clean_diagnosis(diagnosis: str) -> str:
        diagnosis = (diagnosis or "").strip()
        if not diagnosis:
            raise ValidationError("diagnosis cannot be empty")
        return diagnosis


class VitalsService:
    def __init__(self, vitals=None, timeline=None):
        self.vitals = vitals or VitalsData()
        self.timeline = timeline or TimelineData()

    @transaction.atomic
    def record(
        self,
        patient: Patient,
        actor: User,
        *,
        heart_rate: int,
        bp_systolic: int,
        bp_diastolic: int,
        temperature_c: Decimal,
        recorded_at: datetime | None = None,
    ) -> Vitals:
        values = {
            "heart_rate": heart_rate,
            "bp_systolic": bp_systolic,
            "bp_diastolic": bp_diastolic,
            "temperature_c": Decimal(str(temperature_c)),
        }
        errors = vitals_errors(values)
        if errors:
            details = "; ".join(f"{field}: {message}" for field, message in errors.items())
            raise ValidationError(f"Invalid vitals - {details}")

        # recorded_at is only passed by the seed, to build history; the API always uses now
        recorded_at = recorded_at or timezone.now()
        vitals = self.vitals.create(patient=patient, recorded_by=actor, recorded_at=recorded_at, **values)
        self.timeline.add(
            patient=patient,
            event_type=EventType.VITALS_RECORDED,
            actor=actor,
            occurred_at=recorded_at,
            summary=f"HR {heart_rate}, BP {bp_systolic}/{bp_diastolic}, Temp {values['temperature_c']}°C",
            payload={"vitals_id": vitals.id},
        )
        _audit_after_commit("vitals.recorded", patient_id=patient.id, vitals_id=vitals.id)
        return vitals

    def latest(self, patient: Patient) -> Vitals | None:
        return self.vitals.latest_for(patient)


class MedicationService:
    def __init__(self, prescriptions=None, timeline=None):
        self.prescriptions = prescriptions or PrescriptionData()
        self.timeline = timeline or TimelineData()

    @transaction.atomic
    def prescribe(
        self,
        patient: Patient,
        actor: User,
        *,
        drug_name: str,
        dose: str,
        route: str,
        frequency: str,
        prescribed_at: datetime | None = None,
    ) -> Prescription:
        prescription = self.prescriptions.create(
            patient=patient,
            prescribed_by=actor,
            prescribed_at=prescribed_at or timezone.now(),
            drug_name=drug_name,
            dose=dose,
            route=route,
            frequency=frequency,
        )
        self.timeline.add(
            patient=patient,
            event_type=EventType.MEDICATION_PRESCRIBED,
            actor=actor,
            occurred_at=prescription.prescribed_at,
            summary=f"Prescribed {drug_name} {dose} {route}, {frequency}",
            payload={"prescription_id": prescription.id},
        )
        _audit_after_commit(
            "medication.prescribed",
            patient_id=patient.id,
            prescription_id=prescription.id,
        )
        return prescription

    @transaction.atomic
    def administer(self, prescription_id: int, actor: User, given_at: datetime | None = None):
        prescription = self.prescriptions.get(prescription_id)
        if prescription is None:
            raise NotFoundError(f"Prescription {prescription_id} not found")
        administration = self.prescriptions.add_administration(
            prescription=prescription, given_by=actor, given_at=given_at or timezone.now()
        )
        self.timeline.add(
            patient=prescription.patient,
            event_type=EventType.MEDICATION_GIVEN,
            actor=actor,
            occurred_at=administration.given_at,
            summary=f"Given {prescription.drug_name} {prescription.dose}",
            payload={"prescription_id": prescription.id},
        )
        _audit_after_commit(
            "medication.administered",
            patient_id=prescription.patient_id,
            prescription_id=prescription.id,
            administration_id=administration.id,
        )
        return administration

    def for_patient(self, patient: Patient):
        return self.prescriptions.for_patient(patient)


class VisitService:
    def __init__(self, visits=None, timeline=None):
        self.visits = visits or VisitData()
        self.timeline = timeline or TimelineData()

    @transaction.atomic
    def record(self, patient: Patient, doctor: User, notes: str, visited_at: datetime | None = None):
        visit = self.visits.create(
            patient=patient, doctor=doctor, notes=notes, visited_at=visited_at or timezone.now()
        )
        self.timeline.add(
            patient=patient,
            event_type=EventType.VISIT,
            actor=doctor,
            occurred_at=visit.visited_at,
            summary=f"Visit by Dr. {doctor.last_name or doctor.username}: {notes[:120]}",
            payload={"visit_id": visit.id},
        )
        _audit_after_commit("visit.recorded", patient_id=patient.id, visit_id=visit.id)
        return visit
