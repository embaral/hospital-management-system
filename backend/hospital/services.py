"""
Service layer: business rules.

- No HTTP here. Errors are domain exceptions that the API layer maps to status codes.
- No ORM queries here. Data access goes through the repositories passed to each service.
- Each write runs in one transaction together with its timeline event. The audit log
  line is written only after the commit succeeds, so the log never reports an action
  that was rolled back.

Permission checks happen in the API layer, before a service is called. Services
assume the caller is allowed. This keeps each service focused on one job and
reusable from places like the seed command.
"""

import logging
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from hospital.domain.exceptions import ConflictError, NotFoundError, ValidationError
from hospital.domain.validators import is_abnormal, is_valid_israeli_id, vitals_errors
from hospital.models import Patient, Prescription, TimelineEvent, User, Vitals, Ward
from hospital.repositories import (
    PatientRepository,
    PrescriptionRepository,
    TimelineRepository,
    VisitRepository,
    VitalsRepository,
    WardRepository,
)

audit = logging.getLogger("hospital.audit")

EventType = TimelineEvent.EventType


def _audit_after_commit(event: str, **fields) -> None:
    transaction.on_commit(lambda: audit.info(event, extra=fields))


@dataclass
class WardGroup:
    ward: Ward
    patients: list[Patient]


class PatientService:
    PATIENT_FIELDS = {
        "national_id",
        "first_name",
        "last_name",
        "sex",
        "birth_date",
        "health_plan",
        "ward",
    }

    def __init__(
        self,
        patients: PatientRepository | None = None,
        wards: WardRepository | None = None,
        timeline: TimelineRepository | None = None,
    ):
        self.patients = patients or PatientRepository()
        self.wards = wards or WardRepository()
        self.timeline = timeline or TimelineRepository()

    # --- reads ---------------------------------------------------------------
    def overview_by_ward(self) -> list[WardGroup]:
        """Every ward, including empty ones, with its patients."""
        groups: OrderedDict[int, WardGroup] = OrderedDict(
            (ward.id, WardGroup(ward=ward, patients=[])) for ward in self.wards.list()
        )
        for patient in self.patients.list_overview():
            groups[patient.ward_id].patients.append(patient)
        return list(groups.values())

    def get(self, patient_id: int) -> Patient:
        patient = self.patients.get(patient_id)
        if patient is None:
            raise NotFoundError(f"Patient {patient_id} not found")
        return patient

    def timeline_for(self, patient_id: int, limit: int = 50) -> list[TimelineEvent]:
        return self.timeline.for_patient(self.get(patient_id), limit=min(max(limit, 1), 200))

    # --- writes --------------------------------------------------------------
    @transaction.atomic
    def create(self, actor: User, *, diagnosis: str, **fields) -> Patient:
        self._validate_identity(fields["national_id"])
        diagnosis = self._clean_diagnosis(diagnosis)
        self._validate_birth_date(fields["birth_date"])
        patient = self.patients.create(diagnosis=diagnosis, **fields)
        self.timeline.add(
            patient=patient,
            event_type=EventType.ADMITTED,
            actor=actor,
            occurred_at=patient.admitted_at,
            summary=f"Admitted to {patient.ward.name}",
            payload={"ward_id": patient.ward_id},
        )
        _audit_after_commit("patient.created", patient_id=patient.id, ward_id=patient.ward_id)
        return patient

    @transaction.atomic
    def update(self, patient_id: int, actor: User, **changes) -> Patient:
        """Update personal details and/or ward. The diagnosis has its own method (doctor only)."""
        patient = self.get(patient_id)
        unknown = set(changes) - self.PATIENT_FIELDS
        if unknown:
            raise ValidationError(f"Cannot update: {', '.join(sorted(unknown))}")
        if "national_id" in changes:
            self._validate_identity(changes["national_id"], exclude_id=patient.id)
        if "birth_date" in changes:
            self._validate_birth_date(changes["birth_date"])

        old_ward = patient.ward
        for field, value in changes.items():
            setattr(patient, field, value)
        self.patients.save(patient, changes.keys())

        if "ward" in changes and changes["ward"].id != old_ward.id:
            self.timeline.add(
                patient=patient,
                event_type=EventType.WARD_CHANGED,
                actor=actor,
                summary=f"Moved from {old_ward.name} to {patient.ward.name}",
                payload={"from_ward_id": old_ward.id, "to_ward_id": patient.ward.id},
            )
        _audit_after_commit("patient.updated", patient_id=patient.id, fields=sorted(changes))
        return patient

    @transaction.atomic
    def delete(self, patient_id: int, actor: User) -> None:
        patient = self.get(patient_id)
        self.patients.delete(patient)
        _audit_after_commit("patient.deleted", patient_id=patient_id)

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
        # The diagnosis text is medical data: it goes in the timeline, not in the logs.
        _audit_after_commit("diagnosis.changed", patient_id=patient.id)
        return patient

    # --- helpers -------------------------------------------------------------
    def _validate_identity(self, national_id: str, exclude_id: int | None = None) -> None:
        if not is_valid_israeli_id(national_id):
            raise ValidationError("national_id is not a valid Israeli ID number")
        if self.patients.national_id_taken(national_id, exclude_id=exclude_id):
            raise ConflictError("A patient with this national_id already exists")

    @staticmethod
    def _validate_birth_date(birth_date) -> None:
        today = timezone.localdate()
        if birth_date > today:
            raise ValidationError("birth_date cannot be in the future")
        if today.year - birth_date.year > 130:
            raise ValidationError("birth_date is more than 130 years ago")

    @staticmethod
    def _clean_diagnosis(diagnosis: str) -> str:
        cleaned = (diagnosis or "").strip()
        if not cleaned:
            raise ValidationError("diagnosis cannot be empty")
        return cleaned


class VitalsService:
    def __init__(
        self,
        vitals: VitalsRepository | None = None,
        timeline: TimelineRepository | None = None,
    ):
        self.vitals = vitals or VitalsRepository()
        self.timeline = timeline or TimelineRepository()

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
        recorded_at = recorded_at or timezone.now()
        if recorded_at > timezone.now():
            errors["recorded_at"] = "cannot be in the future"
        if errors:
            details = "; ".join(f"{field}: {message}" for field, message in errors.items())
            raise ValidationError(f"Invalid vitals - {details}")

        abnormal = is_abnormal(values)
        vitals = self.vitals.create(
            patient=patient,
            recorded_by=actor,
            recorded_at=recorded_at,
            is_abnormal=abnormal,
            **values,
        )
        self.timeline.add(
            patient=patient,
            event_type=EventType.VITALS_RECORDED,
            actor=actor,
            occurred_at=recorded_at,
            summary=(
                f"HR {heart_rate}, BP {bp_systolic}/{bp_diastolic}, "
                f"Temp {values['temperature_c']}°C" + (" (abnormal)" if abnormal else "")
            ),
            payload={"vitals_id": vitals.id, **{k: str(v) for k, v in values.items()}},
        )
        _audit_after_commit(
            "vitals.recorded", patient_id=patient.id, vitals_id=vitals.id, abnormal=abnormal
        )
        return vitals

    def latest(self, patient: Patient) -> Vitals | None:
        return self.vitals.latest_for(patient)


class MedicationService:
    def __init__(
        self,
        prescriptions: PrescriptionRepository | None = None,
        timeline: TimelineRepository | None = None,
    ):
        self.prescriptions = prescriptions or PrescriptionRepository()
        self.timeline = timeline or TimelineRepository()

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
        fields = {
            "drug_name": drug_name.strip(),
            "dose": dose.strip(),
            "route": route.strip(),
            "frequency": frequency.strip(),
        }
        empty = [name for name, value in fields.items() if not value]
        if empty:
            raise ValidationError(f"Required: {', '.join(empty)}")
        prescription = self.prescriptions.create(
            patient=patient,
            prescribed_by=actor,
            prescribed_at=prescribed_at or timezone.now(),
            **fields,
        )
        self.timeline.add(
            patient=patient,
            event_type=EventType.MEDICATION_PRESCRIBED,
            actor=actor,
            occurred_at=prescription.prescribed_at,
            summary=f"Prescribed {fields['drug_name']} {fields['dose']} {fields['route']}, {fields['frequency']}",
            payload={"prescription_id": prescription.id},
        )
        _audit_after_commit(
            "medication.prescribed",
            patient_id=patient.id,
            prescription_id=prescription.id,
            drug_name=fields["drug_name"],
            dose=fields["dose"],
        )
        return prescription

    @transaction.atomic
    def administer(
        self, prescription_id: int, actor: User, given_at: datetime | None = None
    ):
        prescription = self.prescriptions.get(prescription_id)
        if prescription is None:
            raise NotFoundError(f"Prescription {prescription_id} not found")
        if prescription.status != Prescription.Status.ACTIVE:
            raise ConflictError("Cannot give a medication that has been discontinued")
        administration = self.prescriptions.add_administration(
            prescription=prescription, given_by=actor, given_at=given_at or timezone.now()
        )
        self.timeline.add(
            patient=prescription.patient,
            event_type=EventType.MEDICATION_GIVEN,
            actor=actor,
            occurred_at=administration.given_at,
            summary=f"Given {prescription.drug_name} {prescription.dose}",
            payload={
                "prescription_id": prescription.id,
                "administration_id": administration.id,
            },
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
    def __init__(
        self,
        visits: VisitRepository | None = None,
        timeline: TimelineRepository | None = None,
    ):
        self.visits = visits or VisitRepository()
        self.timeline = timeline or TimelineRepository()

    @transaction.atomic
    def record(self, patient: Patient, doctor: User, notes: str, visited_at: datetime | None = None):
        notes = (notes or "").strip()
        if not notes:
            raise ValidationError("notes cannot be empty")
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
