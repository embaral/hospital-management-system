"""
Seed demo data: 6 wards (one left empty on purpose), 18 patients, 3 staff users.

Data goes through the service layer, not straight INSERTs, so the timeline events
are created exactly as they would be in the app. Dates are relative to "now", so
the data always looks recent. The command is idempotent: it does nothing if wards
already exist, unless --reset is passed.

    python manage.py seed [--reset]
"""

import random
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from hospital.domain.roles import Role
from hospital.domain.validators import israeli_id_check_digit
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
    ("IM-A", "Internal Medicine A"),
    ("IM-B", "Internal Medicine B"),  # left empty to show the empty-ward state
    ("ICU", "Intensive Care"),
    ("SURG", "Surgery / Post-Op"),
    ("PED", "Pediatrics"),
]

# ward code -> [(first, last, sex, age_years, health_plan, diagnosis, [(drug, dose, route, freq)])]
PATIENTS = {
    "ER": [
        ("Yossi", "Levi", "M", 54, "clalit", "Chest pain, rule out ACS",
         [("Aspirin", "300 mg", "PO", "once")]),
        ("Dana", "Mizrahi", "F", 31, "maccabi", "Acute asthma exacerbation",
         [("Salbutamol", "5 mg", "Nebulizer", "every 4 hours")]),
        ("Avi", "Peretz", "M", 67, "meuhedet", "Syncope",
         [("Normal saline", "1000 ml", "IV", "over 8 hours")]),
        ("Noa", "Friedman", "F", 24, "leumit", "Forearm fracture",
         [("Paracetamol", "1 g", "PO", "every 6 hours")]),
    ],
    "IM-A": [
        ("Moshe", "Biton", "M", 78, "clalit", "Community-acquired pneumonia",
         [("Ceftriaxone", "1 g", "IV", "once daily"), ("Paracetamol", "1 g", "PO", "every 6 hours")]),
        ("Rivka", "Shapiro", "F", 82, "maccabi", "Congestive heart failure",
         [("Furosemide", "40 mg", "IV", "twice daily")]),
        ("Eli", "Katz", "M", 59, "clalit", "Diabetic ketoacidosis",
         [("Insulin regular", "0.1 unit/kg", "IV", "hourly infusion")]),
        ("Sarah", "Azoulay", "F", 46, "meuhedet", "Cellulitis, left leg",
         [("Cefazolin", "1 g", "IV", "every 8 hours")]),
    ],
    "ICU": [
        ("David", "Golan", "M", 63, "clalit", "Septic shock",
         [("Norepinephrine", "0.1 mcg/kg/min", "IV", "continuous"),
          ("Meropenem", "1 g", "IV", "every 8 hours")]),
        ("Michal", "Ben-David", "F", 38, "maccabi", "Post-cardiac arrest care",
         [("Propofol", "20 mcg/kg/min", "IV", "continuous")]),
        ("Haim", "Ohana", "M", 71, "leumit", "COPD exacerbation, ventilated",
         [("Methylprednisolone", "40 mg", "IV", "once daily")]),
    ],
    "SURG": [
        ("Tamar", "Dahan", "F", 29, "maccabi", "Post laparoscopic appendectomy",
         [("Metamizole", "1 g", "IV", "every 8 hours")]),
        ("Yaakov", "Amar", "M", 74, "clalit", "Post hip replacement",
         [("Enoxaparin", "40 mg", "SC", "once daily"), ("Tramadol", "50 mg", "PO", "every 8 hours")]),
        ("Liat", "Rosen", "F", 52, "meuhedet", "Post cholecystectomy",
         [("Paracetamol", "1 g", "IV", "every 6 hours")]),
        ("Omer", "Halevi", "M", 41, "clalit", "Small bowel obstruction",
         [("Ondansetron", "4 mg", "IV", "every 8 hours")]),
    ],
    "PED": [
        ("Itai", "Sasson", "M", 0, "clalit", "Bronchiolitis (RSV)",  # 4-month-old infant
         [("Saline drops", "2 drops", "Nasal", "every 4 hours")]),
        ("Maya", "Klein", "F", 7, "maccabi", "Acute gastroenteritis",
         [("Ondansetron", "2 mg", "PO", "every 8 hours")]),
        ("Ariel", "Nachum", "M", 12, "leumit", "Appendicitis, pre-op",
         [("Ceftriaxone", "1 g", "IV", "once daily")]),
    ],
}


class Command(BaseCommand):
    help = "Seed demo wards, patients and staff users"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete existing data first")

    @transaction.atomic
    def handle(self, *args, reset: bool = False, **options):
        if reset:
            Patient.objects.all().delete()
            Ward.objects.all().delete()
            User.objects.filter(username__in=[u[0] for u in USERS]).delete()
        elif Ward.objects.exists():
            self.stdout.write("Data already seeded, skipping (use --reset to reseed).")
            return

        rng = random.Random(42)  # deterministic: same data on every machine
        users = self._create_users()
        wards = {code: Ward.objects.create(code=code, name=name) for code, name in WARDS}
        count = 0
        for ward_code, patients in PATIENTS.items():
            for spec in patients:
                self._create_patient(rng, users, wards[ward_code], *spec)
                count += 1
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(wards)} wards, {count} patients."))

    @staticmethod
    def _create_users() -> dict[Role, User]:
        users = {}
        for username, password, role, first, last in USERS:
            user = User(username=username, role=role, first_name=first, last_name=last)
            user.set_password(password)
            user.save()
            users[role] = user
        return users

    def _create_patient(self, rng, users, ward, first, last, sex, age, plan, diagnosis, meds):
        doctor, nurse, secretary = users[Role.DOCTOR], users[Role.NURSE], users[Role.SECRETARY]
        now = timezone.now()
        # events start a few days ago so the timeline spans several days
        start = now - timedelta(days=rng.randint(2, 4), hours=rng.randint(0, 10))
        today = date.today()
        birth_date = (
            today - timedelta(days=120)
            if age == 0
            else date(today.year - age, rng.randint(1, 12), rng.randint(1, 28))
        )
        first_eight = f"{rng.randint(10_000_000, 39_999_999)}"

        patient = PatientService().create(
            secretary,
            national_id=first_eight + israeli_id_check_digit(first_eight),
            first_name=first,
            last_name=last,
            sex=sex,
            birth_date=birth_date,
            health_plan=plan,
            ward=ward,
            diagnosis=diagnosis,
        )

        VisitService().record(
            patient, doctor, f"Initial assessment. Working diagnosis: {diagnosis}.",
            visited_at=start + timedelta(hours=1),
        )

        medication = MedicationService()
        for drug, dose, route, frequency in meds:
            prescription = medication.prescribe(
                patient, doctor, drug_name=drug, dose=dose, route=route, frequency=frequency,
                prescribed_at=start + timedelta(hours=2),
            )
            for day in range(1, 3):
                given_at = start + timedelta(days=day - 1, hours=3 + rng.randint(0, 4))
                if given_at < now:
                    medication.administer(prescription.id, nurse, given_at=given_at)

        vitals = VitalsService()
        days_in = (now - start).days
        for day in range(days_in + 1):
            recorded_at = start + timedelta(days=day, hours=1 + rng.randint(0, 6))
            if recorded_at >= now:
                break
            vitals.record(
                patient, nurse,
                heart_rate=rng.randint(62, 118),
                bp_systolic=rng.randint(100, 150),
                bp_diastolic=rng.randint(60, 92),
                temperature_c=Decimal(str(round(rng.uniform(36.4, 38.6), 1))),
                recorded_at=recorded_at,
            )

        follow_up_at = start + timedelta(days=2, hours=1)
        if follow_up_at < now:
            VisitService().record(
                patient, doctor, "Follow-up. Clinically improving, continue current treatment.",
                visited_at=follow_up_at,
            )
