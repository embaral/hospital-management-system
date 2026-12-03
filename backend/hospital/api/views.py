"""API views: check permissions, validate input, call a service."""

import logging
import random
import time

from django.conf import settings
from django.contrib.auth import authenticate
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken

from hospital.api import serializers as s
from hospital.api.permissions import RolePermission
from hospital.data_access import UserData, WardData
from hospital.domain.roles import Permission
from hospital.logging_utils import set_user_context
from hospital.services import (
    MedicationService,
    PatientService,
    VisitService,
    VitalsService,
)

security = logging.getLogger("hospital.security")


class ServiceUnavailable(APIException):
    status_code = 503
    default_detail = "The patient overview is temporarily unavailable, please retry"
    default_code = "service_unavailable"


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    return forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")


class ProtectedView(APIView):
    permission_classes = [RolePermission]
    required_permissions: dict[str, Permission] = {}


# --- auth -------------------------------------------------------------------------
class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    # limits password guessing: too many attempts from one IP get 429 (rate in settings)
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        data = s.LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        username = data.validated_data["username"]
        user = authenticate(request, username=username, password=data.validated_data["password"])

        if user is None:
            # Same message for every failure, so callers can't probe which usernames
            # exist. The log keeps the real reason for whoever investigates.
            exists = UserData().get_by_username(username) is not None
            security.warning(
                "auth.login.failure",
                extra={
                    "username": username,
                    "reason": "bad_password" if exists else "unknown_user",
                    "client_ip": _client_ip(request),
                },
            )
            return Response(
                {"error": {"code": "invalid_credentials", "message": "Invalid username or password"}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        set_user_context(user.id, user.role)
        token = AccessToken.for_user(user)
        security.info(
            "auth.login.success",
            extra={"username": user.username, "client_ip": _client_ip(request)},
        )
        return Response({"access_token": str(token), "user": s.UserSerializer(user).data})


# --- wards & patients -------------------------------------------------------------
class WardListView(ProtectedView):
    required_permissions = {"GET": Permission.VIEW_PATIENTS}

    def get(self, request):
        return Response(s.WardSerializer(WardData().list(), many=True).data)


def simulate_slow_overview_query() -> None:
    # simulates a slow overview query (required by the assignment); see PATIENT_LIST_* settings
    time.sleep(settings.PATIENT_LIST_DELAY_MS / 1000)
    if random.random() < settings.PATIENT_LIST_FAILURE_RATE:
        raise ServiceUnavailable()


class PatientCollectionView(ProtectedView):
    required_permissions = {
        "GET": Permission.VIEW_PATIENTS,
        "POST": Permission.MANAGE_PATIENTS,
    }

    def get(self, request):
        """Every ward with its patients (the deliberately slow endpoint)."""
        simulate_slow_overview_query()
        groups = PatientService().overview_by_ward()
        return Response(s.WardGroupSerializer(groups, many=True).data)

    def post(self, request):
        data = s.PatientWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        patient = PatientService().create(request.user, **data.validated_data)
        return Response(_patient_detail(patient), status=status.HTTP_201_CREATED)


def _patient_detail(patient) -> dict:
    context = {
        "latest_vitals": VitalsService().latest(patient),
        "prescriptions": MedicationService().for_patient(patient),
    }
    return s.PatientDetailSerializer(patient, context=context).data


class PatientDetailView(ProtectedView):
    required_permissions = {
        "GET": Permission.VIEW_PATIENTS,
        "PATCH": Permission.MANAGE_PATIENTS,
        "DELETE": Permission.MANAGE_PATIENTS,
    }

    def get(self, request, patient_id: int):
        return Response(_patient_detail(PatientService().get(patient_id)))

    def patch(self, request, patient_id: int):
        data = s.PatientWriteSerializer(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        patient = PatientService().update(patient_id, request.user, **data.validated_data)
        return Response(_patient_detail(patient))

    def delete(self, request, patient_id: int):
        PatientService().discharge(patient_id, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PatientDiagnosisView(ProtectedView):
    required_permissions = {"PUT": Permission.CHANGE_DIAGNOSIS}

    def put(self, request, patient_id: int):
        data = s.DiagnosisSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        patient = PatientService().change_diagnosis(
            patient_id, request.user, data.validated_data["diagnosis"]
        )
        return Response(_patient_detail(patient))


class PatientTimelineView(ProtectedView):
    required_permissions = {"GET": Permission.VIEW_PATIENTS}

    def get(self, request, patient_id: int):
        try:
            limit = int(request.query_params.get("limit", 50))
        except ValueError:
            limit = 50
        events = PatientService().timeline_for(patient_id, limit=limit)
        return Response(s.TimelineEventSerializer(events, many=True).data)


# --- clinical actions -------------------------------------------------------------
class PatientVitalsView(ProtectedView):
    required_permissions = {"POST": Permission.RECORD_VITALS}

    def post(self, request, patient_id: int):
        patient = PatientService().get(patient_id)
        data = s.VitalsSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        vitals = VitalsService().record(patient, request.user, **data.validated_data)
        return Response(s.VitalsSerializer(vitals).data, status=status.HTTP_201_CREATED)


class PatientPrescriptionsView(ProtectedView):
    required_permissions = {"POST": Permission.PRESCRIBE}

    def post(self, request, patient_id: int):
        patient = PatientService().get(patient_id)
        data = s.PrescriptionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        prescription = MedicationService().prescribe(patient, request.user, **data.validated_data)
        return Response(s.PrescriptionSerializer(prescription).data, status=status.HTTP_201_CREATED)


class AdministrationView(ProtectedView):
    required_permissions = {"POST": Permission.ADMINISTER_MEDICATION}

    def post(self, request, prescription_id: int):
        data = s.AdministrationSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        administration = MedicationService().administer(
            prescription_id, request.user, given_at=data.validated_data.get("given_at")
        )
        return Response(
            s.AdministrationSerializer(administration).data, status=status.HTTP_201_CREATED
        )


class PatientVisitsView(ProtectedView):
    required_permissions = {"POST": Permission.RECORD_VISIT}

    def post(self, request, patient_id: int):
        patient = PatientService().get(patient_id)
        data = s.VisitSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        visit = VisitService().record(patient, request.user, **data.validated_data)
        return Response(s.VisitSerializer(visit).data, status=status.HTTP_201_CREATED)
