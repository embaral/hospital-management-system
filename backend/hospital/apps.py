from django.apps import AppConfig


class HospitalConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "hospital"

    def ready(self):
        # Register the OpenAPI extension for our authentication class.
        from hospital.api import schema  # noqa: F401
