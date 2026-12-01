"""
Data-access layer: the only module that runs ORM queries.

Services depend on these classes, not on the ORM. They receive them through
their constructor (Dependency Inversion), so a test can pass a fake instead.
"""

from collections.abc import Iterable

from django.db.models import Count, Max, Q, QuerySet

from hospital.models import (
    MedicationAdministration,
    Patient,
    Prescription,
    TimelineEvent,
    User,
    Visit,
    Vitals,
    Ward,
)


class WardRepository:
    def list(self) -> QuerySet[Ward]:
        return Ward.objects.all()

    def get(self, ward_id: int) -> Ward | None:
        return Ward.objects.filter(pk=ward_id).first()

    def get_by_code(self, code: str) -> Ward | None:
        return Ward.objects.filter(code=code).first()


class PatientRepository:
    def list_overview(self) -> QuerySet[Patient]:
        """All patients with the at-a-glance fields the main page needs, in one query."""
        return Patient.objects.select_related("ward").annotate(
            last_vitals_at=Max("vitals__recorded_at"),
            active_medications=Count(
                "prescriptions",
                filter=Q(prescriptions__status=Prescription.Status.ACTIVE),
                distinct=True,
            ),
        )

    def get(self, patient_id: int) -> Patient | None:
        return Patient.objects.select_related("ward").filter(pk=patient_id).first()

    def national_id_taken(self, national_id: str, exclude_id: int | None = None) -> bool:
        query = Patient.objects.filter(national_id=national_id)
        if exclude_id is not None:
            query = query.exclude(pk=exclude_id)
        return query.exists()

    def create(self, **fields) -> Patient:
        return Patient.objects.create(**fields)

    def save(self, patient: Patient, fields: Iterable[str]) -> Patient:
        patient.save(update_fields=[*fields, "updated_at"])
        return patient

    def delete(self, patient: Patient) -> None:
        # Vitals, prescriptions, visits and timeline events go with it (ON DELETE CASCADE).
        patient.delete()


class VitalsRepository:
    def create(self, **fields) -> Vitals:
        return Vitals.objects.create(**fields)

    def latest_for(self, patient: Patient) -> Vitals | None:
        # Latest by when it was measured, not when it was entered.
        return patient.vitals.order_by("-recorded_at", "-id").first()


class PrescriptionRepository:
    def create(self, **fields) -> Prescription:
        return Prescription.objects.create(**fields)

    def get(self, prescription_id: int) -> Prescription | None:
        return Prescription.objects.select_related("patient").filter(pk=prescription_id).first()

    def for_patient(self, patient: Patient) -> QuerySet[Prescription]:
        return patient.prescriptions.annotate(last_given_at=Max("administrations__given_at"))

    def add_administration(self, **fields) -> MedicationAdministration:
        return MedicationAdministration.objects.create(**fields)


class VisitRepository:
    def create(self, **fields) -> Visit:
        return Visit.objects.create(**fields)


class TimelineRepository:
    def add(self, **fields) -> TimelineEvent:
        return TimelineEvent.objects.create(**fields)

    def for_patient(self, patient: Patient, limit: int) -> list[TimelineEvent]:
        return list(patient.timeline.select_related("actor")[:limit])


class UserRepository:
    def get_by_username(self, username: str) -> User | None:
        return User.objects.filter(username=username).first()
