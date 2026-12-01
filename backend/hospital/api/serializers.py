"""
Request and response shapes. Serializers check input format (types, required
fields); business rules are checked in the service layer.
"""

from rest_framework import serializers

from hospital.domain.roles import permissions_for
from hospital.models import Patient, Prescription, TimelineEvent, User, Visit, Vitals, Ward


# --- auth -------------------------------------------------------------------------
class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "full_name", "role", "permissions"]

    def get_full_name(self, user) -> str:
        return user.get_full_name() or user.username

    def get_permissions(self, user) -> list[str]:
        return sorted(permissions_for(user.role))


class LoginResponseSerializer(serializers.Serializer):
    access_token = serializers.CharField()
    user = UserSerializer()


class StaffRefSerializer(serializers.ModelSerializer):
    """Who did something, as shown in the UI."""

    name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "name", "role"]

    def get_name(self, user) -> str:
        return user.get_full_name() or user.username


# --- wards & list -----------------------------------------------------------------
class WardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ward
        fields = ["id", "code", "name"]


class PatientListItemSerializer(serializers.ModelSerializer):
    age = serializers.IntegerField(read_only=True)
    last_vitals_at = serializers.DateTimeField(read_only=True)
    active_medications = serializers.IntegerField(read_only=True)

    class Meta:
        model = Patient
        fields = [
            "id", "national_id", "first_name", "last_name", "sex", "age",
            "diagnosis", "admitted_at", "last_vitals_at", "active_medications",
        ]


class WardGroupSerializer(serializers.Serializer):
    ward = WardSerializer()
    patients = PatientListItemSerializer(many=True)


# --- clinical data ----------------------------------------------------------------
class VitalsSerializer(serializers.ModelSerializer):
    recorded_by = StaffRefSerializer(read_only=True)

    class Meta:
        model = Vitals
        fields = [
            "id", "heart_rate", "bp_systolic", "bp_diastolic", "temperature_c",
            "recorded_at", "recorded_by", "is_abnormal",
        ]
        read_only_fields = ["id", "recorded_by", "is_abnormal"]
        extra_kwargs = {"recorded_at": {"required": False}}


class PrescriptionSerializer(serializers.ModelSerializer):
    prescribed_by = StaffRefSerializer(read_only=True)
    last_given_at = serializers.DateTimeField(read_only=True, allow_null=True)

    class Meta:
        model = Prescription
        fields = [
            "id", "drug_name", "dose", "route", "frequency", "status",
            "prescribed_by", "prescribed_at", "last_given_at",
        ]
        read_only_fields = ["id", "status", "prescribed_by", "prescribed_at", "last_given_at"]


class AdministrationSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    prescription_id = serializers.IntegerField(read_only=True)
    given_by = StaffRefSerializer(read_only=True)
    given_at = serializers.DateTimeField(required=False)


class VisitSerializer(serializers.ModelSerializer):
    doctor = StaffRefSerializer(read_only=True)

    class Meta:
        model = Visit
        fields = ["id", "notes", "visited_at", "doctor"]
        read_only_fields = ["id", "doctor"]
        extra_kwargs = {"visited_at": {"required": False}}


class TimelineEventSerializer(serializers.ModelSerializer):
    actor = StaffRefSerializer(read_only=True)

    class Meta:
        model = TimelineEvent
        fields = ["id", "event_type", "occurred_at", "summary", "actor", "payload"]


# --- patient detail & writes ------------------------------------------------------
class PatientDetailSerializer(serializers.ModelSerializer):
    ward = WardSerializer(read_only=True)
    age = serializers.IntegerField(read_only=True)
    latest_vitals = serializers.SerializerMethodField()
    prescriptions = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        fields = [
            "id", "national_id", "first_name", "last_name", "sex", "birth_date", "age",
            "health_plan", "ward", "diagnosis", "admitted_at", "latest_vitals", "prescriptions",
        ]

    def get_latest_vitals(self, patient) -> dict | None:
        vitals = self.context.get("latest_vitals")
        return VitalsSerializer(vitals).data if vitals else None

    def get_prescriptions(self, patient) -> list[dict]:
        return PrescriptionSerializer(self.context.get("prescriptions", []), many=True).data


class PatientWriteSerializer(serializers.ModelSerializer):
    """Input for create (all fields) and update (partial, no diagnosis)."""

    ward_id = serializers.PrimaryKeyRelatedField(source="ward", queryset=Ward.objects.all())

    class Meta:
        model = Patient
        fields = [
            "national_id", "first_name", "last_name", "sex", "birth_date",
            "health_plan", "ward_id", "diagnosis",
        ]
        # Uniqueness is checked by the service (409), not here.
        extra_kwargs = {"national_id": {"validators": []}}


class DiagnosisSerializer(serializers.Serializer):
    diagnosis = serializers.CharField(max_length=255)
