"""Data access layer: all database queries live here."""

from collections.abc import Iterable

from django.db.models import Max, QuerySet

from hospital.crypto import blind_index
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


class WardData:
    def list(self) -> QuerySet[Ward]:
        return Ward.objects.all()


def _in_hospital() -> QuerySet[Patient]:
    # discharged patients are kept in the database but never shown or changed
    return Patient.objects.filter(discharged_at__isnull=True)


class PatientData:
    def list_overview(self) -> QuerySet[Patient]:
        # one query for the main page: patient + ward + time of last vitals
        return _in_hospital().select_related("ward").annotate(
            last_vitals_at=Max("vitals__recorded_at")
        )

    def get(self, patient_id: int) -> Patient | None:
        return _in_hospital().select_related("ward").filter(pk=patient_id).first()

    def national_id_taken(self, national_id: str, exclude_id: int | None = None) -> bool:
        query = _in_hospital().filter(national_id_hash=blind_index(national_id))
        if exclude_id is not None:
            query = query.exclude(pk=exclude_id)
        return query.exists()

    def create(self, **fields) -> Patient:
        return Patient.objects.create(**fields, national_id_hash=blind_index(fields["national_id"]))

    def save(self, patient: Patient, fields: Iterable[str]) -> Patient:
        fields = [*fields, "updated_at"]
        if "national_id" in fields:
            patient.national_id_hash = blind_index(patient.national_id)
            fields.append("national_id_hash")
        patient.save(update_fields=fields)
        return patient

    def purge_discharged_before(self, cutoff) -> list[int]:
        """Really delete patients discharged before the cutoff (with their records). Returns their ids."""
        expired = Patient.objects.filter(discharged_at__lt=cutoff)
        ids = list(expired.values_list("id", flat=True))
        expired.delete()  # vitals, prescriptions, visits and timeline go with them
        return ids


class VitalsData:
    def create(self, **fields) -> Vitals:
        return Vitals.objects.create(**fields)

    def latest_for(self, patient: Patient) -> Vitals | None:
        return patient.vitals.order_by("-recorded_at", "-id").first()


class PrescriptionData:
    def create(self, **fields) -> Prescription:
        return Prescription.objects.create(**fields)

    def get(self, prescription_id: int) -> Prescription | None:
        return (
            Prescription.objects.select_related("patient")
            .filter(pk=prescription_id, patient__discharged_at__isnull=True)
            .first()
        )

    def for_patient(self, patient: Patient) -> QuerySet[Prescription]:
        return patient.prescriptions.annotate(last_given_at=Max("administrations__given_at"))

    def add_administration(self, **fields) -> MedicationAdministration:
        return MedicationAdministration.objects.create(**fields)


class VisitData:
    def create(self, **fields) -> Visit:
        return Visit.objects.create(**fields)


class TimelineData:
    def add(self, **fields) -> TimelineEvent:
        return TimelineEvent.objects.create(**fields)

    def for_patient(self, patient: Patient, limit: int) -> list[TimelineEvent]:
        return list(patient.timeline.select_related("actor")[:limit])


class UserData:
    def get_by_username(self, username: str) -> User | None:
        return User.objects.filter(username=username).first()
