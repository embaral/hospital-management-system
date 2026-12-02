"""End-to-end API behaviour: auth, role enforcement, error format, the slow endpoint."""

from datetime import date

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from hospital.models import Patient, User, Ward
from hospital.services import MedicationService, PatientService

pytestmark = pytest.mark.django_db

API = "/api/v1"


@pytest.fixture(autouse=True)
def reset_login_throttle():
    # the throttle counts attempts in the cache, which would carry over between tests
    cache.clear()


@pytest.fixture(autouse=True)
def no_delay(settings):
    settings.PATIENT_LIST_DELAY_MS = 0
    settings.PATIENT_LIST_FAILURE_RATE = 0


@pytest.fixture
def users():
    return {
        role: User.objects.create_user(f"{role}_user", password="pass12345", role=role)
        for role in ("doctor", "nurse", "secretary")
    }


@pytest.fixture
def ward():
    return Ward.objects.create(code="ER", name="Emergency")


@pytest.fixture
def patient(ward, users):
    return PatientService().create(
        users["secretary"],
        national_id="123456782", first_name="Dana", last_name="Levi", sex="F",
        birth_date=date(1990, 1, 1), health_plan="clalit", ward=ward, diagnosis="Pneumonia",
    )


def client_for(user) -> APIClient:
    client = APIClient()
    response = client.post(f"{API}/auth/login", {"username": user.username, "password": "pass12345"})
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access_token']}")
    return client


# --- authentication ---------------------------------------------------------------
def test_login_is_throttled_after_too_many_attempts(users):
    client = APIClient()
    for _ in range(10):
        client.post(f"{API}/auth/login", {"username": "nurse_user", "password": "wrong"})

    response = client.post(f"{API}/auth/login", {"username": "nurse_user", "password": "pass12345"})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "throttled"
    assert "Retry-After" in response


def test_login_returns_token_and_permissions(users):
    response = APIClient().post(f"{API}/auth/login", {"username": "nurse_user", "password": "pass12345"})
    assert response.status_code == 200
    assert response.data["user"]["role"] == "nurse"
    assert "administer_medication" in response.data["user"]["permissions"]


def test_login_failure_is_401_and_logged(users, caplog):
    with caplog.at_level("WARNING", logger="hospital.security"):
        response = APIClient().post(f"{API}/auth/login", {"username": "nurse_user", "password": "wrong"})
    assert response.status_code == 401
    record = next(r for r in caplog.records if r.getMessage() == "auth.login.failure")
    assert record.reason == "bad_password"
    assert "wrong" not in caplog.text  # never log passwords


def test_requests_without_token_get_401(patient):
    response = APIClient().get(f"{API}/patients/{patient.id}")
    assert response.status_code == 401
    assert response["WWW-Authenticate"].startswith("Bearer")


def test_head_is_treated_like_get(users, patient):
    assert client_for(users["nurse"]).head(f"{API}/patients/{patient.id}").status_code == 200


def test_forged_token_gets_401(patient):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer not.a.real.token")
    assert client.get(f"{API}/patients/{patient.id}").status_code == 401


# --- role enforcement -------------------------------------------------------------
@pytest.mark.parametrize(
    "role, expected",
    [("doctor", 201), ("nurse", 403), ("secretary", 403)],
)
def test_only_doctors_prescribe(role, expected, users, patient):
    response = client_for(users[role]).post(
        f"{API}/patients/{patient.id}/prescriptions",
        {"drug_name": "Aspirin", "dose": "100 mg", "route": "PO", "frequency": "daily"},
    )
    assert response.status_code == expected


@pytest.mark.parametrize(
    "role, expected",
    [("doctor", 201), ("nurse", 201), ("secretary", 403)],
)
def test_doctors_and_nurses_give_medication(role, expected, users, patient):
    prescription = MedicationService().prescribe(
        patient, users["doctor"], drug_name="A", dose="1", route="PO", frequency="d"
    )
    response = client_for(users[role]).post(f"{API}/prescriptions/{prescription.id}/administrations")
    assert response.status_code == expected


@pytest.mark.parametrize(
    "role, expected",
    [("doctor", 201), ("nurse", 201), ("secretary", 403)],
)
def test_doctors_and_nurses_record_vitals(role, expected, users, patient):
    response = client_for(users[role]).post(
        f"{API}/patients/{patient.id}/vitals",
        {"heart_rate": 80, "bp_systolic": 120, "bp_diastolic": 80, "temperature_c": "37.0"},
    )
    assert response.status_code == expected


@pytest.mark.parametrize("role, expected", [("doctor", 200), ("nurse", 403), ("secretary", 403)])
def test_only_doctors_change_diagnosis(role, expected, users, patient):
    response = client_for(users[role]).put(
        f"{API}/patients/{patient.id}/diagnosis", {"diagnosis": "Sepsis"}
    )
    assert response.status_code == expected


@pytest.mark.parametrize("role, expected", [("doctor", 403), ("nurse", 403), ("secretary", 204)])
def test_only_secretaries_delete_patients(role, expected, users, patient):
    assert client_for(users[role]).delete(f"{API}/patients/{patient.id}").status_code == expected


def test_deleted_patient_disappears_from_the_api_but_stays_in_the_database(users, patient):
    client = client_for(users["secretary"])
    assert client.delete(f"{API}/patients/{patient.id}").status_code == 204

    assert client.get(f"{API}/patients/{patient.id}").status_code == 404
    listed = [p["id"] for group in client.get(f"{API}/patients").data for p in group["patients"]]
    assert patient.id not in listed
    assert Patient.objects.filter(pk=patient.pk, discharged_at__isnull=False).exists()


def test_permission_denied_is_logged(users, patient, caplog):
    with caplog.at_level("WARNING", logger="hospital.security"):
        client_for(users["secretary"]).put(f"{API}/patients/{patient.id}/diagnosis", {"diagnosis": "X"})
    record = next(r for r in caplog.records if r.getMessage() == "auth.permission_denied")
    assert record.required_permission == "change_diagnosis"
    assert record.role == "secretary"


def test_role_change_takes_effect_without_new_token(users, patient):
    client = client_for(users["doctor"])
    users["doctor"].role = "secretary"
    users["doctor"].save()
    response = client.put(f"{API}/patients/{patient.id}/diagnosis", {"diagnosis": "Sepsis"})
    assert response.status_code == 403


# --- patients CRUD & error format -------------------------------------------------
def test_create_patient_and_get_it_back(users, ward):
    client = client_for(users["secretary"])
    response = client.post(
        f"{API}/patients",
        {
            "national_id": "000000018", "first_name": "Avi", "last_name": "Cohen", "sex": "M",
            "birth_date": "1980-05-05", "health_plan": "maccabi", "ward_id": ward.id,
            "diagnosis": "Syncope",
        },
    )
    assert response.status_code == 201
    detail = client.get(f"{API}/patients/{response.data['id']}")
    assert detail.data["ward"]["name"] == "Emergency"
    assert detail.data["admitted_at"] is not None
    assert detail.data["latest_vitals"] is None


def test_secretary_moves_patient_to_another_ward(users, patient):
    icu = Ward.objects.create(code="ICU", name="Intensive Care")
    response = client_for(users["secretary"]).patch(f"{API}/patients/{patient.id}", {"ward_id": icu.id})
    assert response.status_code == 200
    assert response.data["ward"]["code"] == "ICU"
    assert patient.timeline.filter(event_type="ward_changed").exists()


def test_nurse_cannot_update_patient(users, patient):
    response = client_for(users["nurse"]).patch(f"{API}/patients/{patient.id}", {"first_name": "X"})
    assert response.status_code == 403


def test_diagnosis_cannot_be_changed_through_patch(users, patient):
    response = client_for(users["secretary"]).patch(f"{API}/patients/{patient.id}", {"diagnosis": "X"})
    assert response.status_code == 422


def test_timeline_with_negative_limit_is_not_an_error(users, patient):
    assert client_for(users["nurse"]).get(f"{API}/patients/{patient.id}/timeline?limit=-5").status_code == 200


def test_unknown_ward_is_422_not_500(users):
    response = client_for(users["secretary"]).post(
        f"{API}/patients",
        {
            "national_id": "000000018", "first_name": "Avi", "last_name": "Cohen", "sex": "M",
            "birth_date": "1980-05-05", "health_plan": "maccabi", "ward_id": 999,
            "diagnosis": "Syncope",
        },
    )
    assert response.status_code == 422
    assert "ward_id" in response.data["error"]["details"]


def test_duplicate_patient_is_409(users, patient, ward):
    response = client_for(users["secretary"]).post(
        f"{API}/patients",
        {
            "national_id": patient.national_id, "first_name": "X", "last_name": "Y", "sex": "M",
            "birth_date": "1980-05-05", "health_plan": "maccabi", "ward_id": ward.id,
            "diagnosis": "Syncope",
        },
    )
    assert response.status_code == 409


def test_missing_patient_has_uniform_error_with_request_id(users):
    response = client_for(users["nurse"]).get(f"{API}/patients/999")
    assert response.status_code == 404
    assert response.data["error"]["code"] == "not_found"
    assert response.data["error"]["request_id"] == response["X-Request-ID"]


def test_implausible_vitals_are_422(users, patient):
    response = client_for(users["nurse"]).post(
        f"{API}/patients/{patient.id}/vitals",
        {"heart_rate": 400, "bp_systolic": 120, "bp_diastolic": 80, "temperature_c": "37.0"},
    )
    assert response.status_code == 422


def test_vitals_time_is_set_by_the_server(users, patient):
    response = client_for(users["nurse"]).post(
        f"{API}/patients/{patient.id}/vitals",
        {"heart_rate": 80, "bp_systolic": 120, "bp_diastolic": 80, "temperature_c": "37.0",
         "recorded_at": "2020-01-01T00:00:00Z"},
    )
    assert response.status_code == 201
    assert not response.data["recorded_at"].startswith("2020")


def test_dose_time_is_set_by_the_server(users, patient):
    prescription = MedicationService().prescribe(
        patient, users["doctor"], drug_name="A", dose="1", route="PO", frequency="d"
    )
    response = client_for(users["nurse"]).post(
        f"{API}/prescriptions/{prescription.id}/administrations", {"given_at": "2020-01-01T00:00:00Z"}
    )
    assert response.status_code == 201
    assert not response.data["given_at"].startswith("2020")


# --- the slow overview endpoint ---------------------------------------------------
def test_patient_list_is_grouped_by_ward_including_empty(users, patient):
    Ward.objects.create(code="PED", name="Pediatrics")
    response = client_for(users["nurse"]).get(f"{API}/patients")
    groups = {g["ward"]["code"]: [p["id"] for p in g["patients"]] for g in response.data}
    assert groups == {"ER": [patient.id], "PED": []}


def test_patient_list_applies_configured_delay(users, patient, settings, monkeypatch):
    slept = []
    monkeypatch.setattr("hospital.api.views.time.sleep", slept.append)
    settings.PATIENT_LIST_DELAY_MS = 3000
    client_for(users["nurse"]).get(f"{API}/patients")
    assert slept == [3.0]


def test_patient_list_failure_simulation_returns_503(users, patient, settings):
    settings.PATIENT_LIST_FAILURE_RATE = 1
    response = client_for(users["nurse"]).get(f"{API}/patients")
    assert response.status_code == 503
    assert response.data["error"]["code"] == "service_unavailable"


def test_other_endpoints_are_not_delayed(users, patient, settings, monkeypatch):
    slept = []
    monkeypatch.setattr("hospital.api.views.time.sleep", slept.append)
    settings.PATIENT_LIST_DELAY_MS = 3000
    client_for(users["nurse"]).get(f"{API}/patients/{patient.id}")
    assert slept == []
    assert Patient.objects.count() == 1
