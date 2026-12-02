"""Delete for good the patients discharged longer ago than the retention period.

    python manage.py purge_discharged --older-than-days 3650

Meant to run on a schedule (cron) in production, by operations only.
"""

from django.core.management.base import BaseCommand

from hospital.services import PatientService


class Command(BaseCommand):
    help = "Permanently delete patients discharged more than N days ago, with all their records."

    def add_arguments(self, parser):
        parser.add_argument(
            "--older-than-days", type=int, required=True, help="the retention period, in days"
        )

    def handle(self, *args, older_than_days: int, **options):
        purged = PatientService().purge_discharged(older_than_days)
        self.stdout.write(f"Purged {purged} patient(s) discharged more than {older_than_days} days ago.")
