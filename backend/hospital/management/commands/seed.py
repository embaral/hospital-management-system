"""Demo data: 4 wards, 14 patients and one user per role.

Run: python manage.py seed (skips if data exists) or python manage.py seed --reset
"""

import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from hospital.domain.roles import Role
from hospital.models import Patient, User, Ward
from hospital.services import MedicationService, PatientService, VisitService, VitalsService

USERS = [
    # username, password, role, first name, last name
    ("dr_house", "doctor123", Role.DOCTOR, "Gregory", "House"),
    ("nurse_joy", "nurse123", Role.NURSE, "Joy", "Cohen"),
    ("pam_beesly", "secretary123", Role.SECRETARY, "Pam", "Beesly"),
]

WARDS = [
    ("ER", "Emergency"),
    ("IM", "Internal Medicine"),
    ("ICU", "Intensive Care"),
    ("SUR", "Surgery"),
]

# ward -> (first, last, sex, age, health plan, diagnosis, (drug, dose, route, frequency))
PATIENTS = {
    "ER": [
        ("Yossi", "Levi", "M", 54, "clalit", "Chest pain", ("Aspirin", "300 mg", "PO", "once")),
        ("Dana", "Mizrahi", "F", 31, "maccabi", "Asthma attack", ("Salbutamol", "5 mg", "Inhaled", "every 4 hours")),
        ("Avi", "Peretz", "M", 67, "meuhedet", "Syncope", ("Saline", "1000 ml", "IV", "over 8 hours")),
        ("Noa", "Friedman", "F", 24, "leumit", "Forearm fracture", ("Paracetamol", "1 g", "PO", "every 6 hours")),
    ],
    "IM": [
        ("Moshe", "Biton", "M", 78, "clalit", "Pneumonia", ("Ceftriaxone", "1 g", "IV", "once daily")),
        ("Rivka", "Shapiro", "F", 82, "maccabi", "Heart failure", ("Furosemide", "40 mg", "IV", "twice daily")),
        ("Eli", "Katz", "M", 59, "clalit", "Diabetic ketoacidosis", ("Insulin", "0.1 unit/kg", "IV", "hourly")),
        ("Sarah", "Azoulay", "F", 46, "meuhedet", "Cellulitis", ("Cefazolin", "1 g", "IV", "every 8 hours")),
    ],
    "ICU": [
        ("David", "Golan", "M", 63, "clalit", "Septic shock", ("Meropenem", "1 g", "IV", "every 8 hours")),
        ("Michal", "Ben-David", "F", 38, "maccabi", "After cardiac arrest",
         ("Propofol", "20 mcg/kg/min", "IV", "continuous")),
        ("Haim", "Ohana", "M", 71, "leumit", "COPD exacerbation", ("Methylprednisolone", "40 mg", "IV", "once daily")),
    ],
    "SUR": [
        ("Itai", "Sasson", "M", 34, "clalit", "Appendicitis", ("Ceftriaxone", "1 g", "IV", "once daily")),
        ("Maya", "Klein", "F", 52, "maccabi", "Cholecystitis", ("Metronidazole", "500 mg", "IV", "every 8 hours")),
        ("Ariel", "Nachum", "M", 27, "leumit", "Inguinal hernia repair", ("Paracetamol", "1 g", "PO", "every 6 hours")),
    ],
}


class Command(BaseCommand):
    help = "Seed demo wards, patients and users"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing data first")

    @transaction.atomic
    def handle(self, *args, reset=False, **options):
        if reset:
            Patient.objects.all().delete()
            Ward.objects.all().delete()
            User.objects.filter(username__in=[u[0] for u in USERS]).delete()
        elif Ward.objects.exists():
            self.stdout.write("Data already seeded, skipping (use --reset to reseed).")
            return

        rng = random.Random(42)  # same data every run
        users = self._create_users()
        wards = {code: Ward.objects.create(code=code, name=name) for code, name in WARDS}
        for ward_code, patients in PATIENTS.items():
            for row in patients:
                self._create_patient(rng, users, wards[ward_code], *row)
        total = sum(map(len, PATIENTS.values()))
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(WARDS)} wards, {total} patients."))

    def _create_users(self):
        users = {}
        for username, password, role, first, last in USERS:
            user = User(username=username, role=role, first_name=first, last_name=last)
            user.set_password(password)
            user.save()
            users[role] = user
        return users

    def _create_patient(self, rng, users, ward, first, last, sex, age, plan, diagnosis, med):
        doctor, nurse, secretary = users[Role.DOCTOR], users[Role.NURSE], users[Role.SECRETARY]
        now = timezone.now()
        # start 2-4 days ago so the timeline spans a few days
        start = now - timedelta(days=rng.randint(2, 4), hours=rng.randint(0, 10))
        today = date.today()

        patient = PatientService().create(
            secretary,
            national_id=str(rng.randint(100_000_000, 399_999_999)),
            first_name=first,
            last_name=last,
            sex=sex,
            birth_date=date(today.year - age, rng.randint(1, 12), rng.randint(1, 28)),
            health_plan=plan,
            ward=ward,
            diagnosis=diagnosis,
        )
        # admitted when the timeline starts, not when the seed ran
        Patient.objects.filter(pk=patient.pk).update(created_at=start)

        VisitService().record(patient, doctor, f"First exam: {diagnosis}.", visited_at=start + timedelta(hours=1))

        drug, dose, route, frequency = med
        medication = MedicationService()
        prescription = medication.prescribe(
            patient, doctor, drug_name=drug, dose=dose, route=route, frequency=frequency,
            prescribed_at=start + timedelta(hours=2),
        )
        for day in range(2):
            medication.administer(prescription.id, nurse, given_at=start + timedelta(days=day, hours=3))

        # one set of vitals per day until now
        day = 0
        while (recorded_at := start + timedelta(days=day, hours=4)) < now:
            VitalsService().record(
                patient, nurse,
                heart_rate=rng.randint(62, 118),
                bp_systolic=rng.randint(100, 150),
                bp_diastolic=rng.randint(60, 92),
                temperature_c=Decimal(str(round(rng.uniform(36.4, 38.6), 1))),
                recorded_at=recorded_at,
            )
            day += 1
