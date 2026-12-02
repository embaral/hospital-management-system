"""
Database models. Persistence only: business rules live in `services.py`.
All timestamps are stored in UTC.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

from hospital.domain.roles import Role
from hospital.domain.validators import age_on


class User(AbstractUser):
    """Staff member. `role` decides what the user may do (see domain/roles.py)."""

    role = models.CharField(max_length=20, choices=[(r.value, r.value.title()) for r in Role])

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"


class Ward(models.Model):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Patient(models.Model):
    class Sex(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other"

    class HealthPlan(models.TextChoices):
        CLALIT = "clalit", "Clalit"
        MACCABI = "maccabi", "Maccabi"
        MEUHEDET = "meuhedet", "Meuhedet"
        LEUMIT = "leumit", "Leumit"

    national_id = models.CharField(max_length=9)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    sex = models.CharField(max_length=1, choices=Sex.choices)
    birth_date = models.DateField()
    health_plan = models.CharField(max_length=20, choices=HealthPlan.choices)
    # PROTECT: a ward that still has patients cannot be deleted by accident.
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="patients")
    diagnosis = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Deleting a patient discharges them: they leave the app but their records are kept
    # until the retention period ends (see the purge_discharged command).
    discharged_at = models.DateTimeField(null=True, blank=True)
    discharged_by = models.ForeignKey(
        "User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["last_name", "first_name"]
        indexes = [models.Index(fields=["ward"])]
        constraints = [
            # unique among patients in the hospital; someone who comes back gets a new record
            models.UniqueConstraint(
                fields=["national_id"],
                condition=models.Q(discharged_at__isnull=True),
                name="unique_national_id_in_hospital",
            )
        ]

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @property
    def age(self) -> int:
        return age_on(self.birth_date, timezone.localdate())

    def __str__(self) -> str:
        return self.full_name


class Vitals(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="vitals")
    heart_rate = models.PositiveSmallIntegerField()
    bp_systolic = models.PositiveSmallIntegerField()
    bp_diastolic = models.PositiveSmallIntegerField()
    temperature_c = models.DecimalField(max_digits=4, decimal_places=1)
    # set when saved; only the seed passes earlier times to build history
    recorded_at = models.DateTimeField(default=timezone.now)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        verbose_name_plural = "vitals"
        ordering = ["-recorded_at", "-id"]
        indexes = [models.Index(fields=["patient", "-recorded_at"])]


class Prescription(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="prescriptions")
    drug_name = models.CharField(max_length=100)
    dose = models.CharField(max_length=50)  # e.g. "500 mg"
    route = models.CharField(max_length=30)  # e.g. "PO", "IV"
    frequency = models.CharField(max_length=50)  # e.g. "every 8 hours"
    prescribed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    prescribed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-prescribed_at", "-id"]


class MedicationAdministration(models.Model):
    """One dose given. A separate record, not a flag, so every dose is kept."""

    prescription = models.ForeignKey(
        Prescription, on_delete=models.CASCADE, related_name="administrations"
    )
    given_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    given_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-given_at", "-id"]


class Visit(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="visits")
    doctor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    notes = models.TextField()
    visited_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-visited_at", "-id"]


class TimelineEvent(models.Model):
    """
    The patient's event feed. Written by the service layer in the same transaction
    as the action it describes, so the feed and the data never disagree. Reading
    the timeline is then a single indexed query.
    """

    class EventType(models.TextChoices):
        VITALS_RECORDED = "vitals_recorded", "Vitals recorded"
        MEDICATION_PRESCRIBED = "medication_prescribed", "Medication prescribed"
        MEDICATION_GIVEN = "medication_given", "Medication given"
        DIAGNOSIS_CHANGED = "diagnosis_changed", "Diagnosis changed"
        VISIT = "visit", "Doctor visit"
        WARD_CHANGED = "ward_changed", "Ward changed"
        DISCHARGED = "discharged", "Discharged"

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="timeline")
    event_type = models.CharField(max_length=40, choices=EventType.choices)
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    occurred_at = models.DateTimeField(default=timezone.now)
    summary = models.CharField(max_length=255)
    payload = models.JSONField(default=dict, blank=True)

    class Meta:
        # id breaks ties between events with the same timestamp, so order is stable.
        ordering = ["-occurred_at", "-id"]
        indexes = [models.Index(fields=["patient", "-occurred_at"])]
