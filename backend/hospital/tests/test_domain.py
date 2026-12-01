"""Pure domain logic: no database needed."""

from datetime import date
from decimal import Decimal

import pytest

from hospital.domain.roles import Permission, Role, has_permission, permissions_for
from hospital.domain.validators import (
    age_on,
    is_abnormal,
    is_valid_israeli_id,
    israeli_id_check_digit,
    vitals_errors,
)

# --- role -> permission matrix (the assignment's table, row by row) ---------------
EXPECTED = {
    Role.DOCTOR: {
        Permission.VIEW_PATIENTS, Permission.PRESCRIBE, Permission.ADMINISTER_MEDICATION,
        Permission.RECORD_VITALS, Permission.CHANGE_DIAGNOSIS, Permission.RECORD_VISIT,
    },
    Role.NURSE: {
        Permission.VIEW_PATIENTS, Permission.ADMINISTER_MEDICATION, Permission.RECORD_VITALS,
    },
    Role.SECRETARY: {Permission.VIEW_PATIENTS, Permission.MANAGE_PATIENTS},
}


@pytest.mark.parametrize("role", list(Role))
@pytest.mark.parametrize("permission", list(Permission))
def test_permission_matrix(role, permission):
    assert has_permission(role, permission) == (permission in EXPECTED[role])


def test_unknown_role_has_no_permissions():
    assert permissions_for("janitor") == frozenset()


# --- Israeli ID ---------------------------------------------------------------------
@pytest.mark.parametrize("value", ["000000018", "123456782", "18"])
def test_valid_israeli_ids(value):
    assert is_valid_israeli_id(value)


@pytest.mark.parametrize("value", ["123456789", "12345678a", "", "1234567890"])
def test_invalid_israeli_ids(value):
    assert not is_valid_israeli_id(value)


def test_check_digit_produces_valid_id():
    assert is_valid_israeli_id("12345678" + israeli_id_check_digit("12345678"))


# --- age ----------------------------------------------------------------------------
@pytest.mark.parametrize(
    "birth, today, expected",
    [
        (date(1990, 6, 15), date(2026, 6, 14), 35),  # birthday tomorrow
        (date(1990, 6, 15), date(2026, 6, 15), 36),  # birthday today
        (date(2026, 8, 1), date(2026, 12, 1), 0),    # infant
        (date(2000, 2, 29), date(2025, 2, 28), 24),  # leap-day birthday, non-leap year
        (date(2000, 2, 29), date(2025, 3, 1), 25),
    ],
)
def test_age_on(birth, today, expected):
    assert age_on(birth, today) == expected


# --- vitals -------------------------------------------------------------------------
NORMAL_VITALS = {
    "heart_rate": 72, "bp_systolic": 120, "bp_diastolic": 80, "temperature_c": Decimal("36.8"),
}


def test_normal_vitals_have_no_errors_and_are_not_abnormal():
    assert vitals_errors(NORMAL_VITALS) == {}
    assert not is_abnormal(NORMAL_VITALS)


@pytest.mark.parametrize(
    "field, value",
    [("heart_rate", 300), ("heart_rate", 10), ("temperature_c", Decimal("50")), ("bp_diastolic", 5)],
)
def test_implausible_vitals_are_rejected(field, value):
    assert field in vitals_errors({**NORMAL_VITALS, field: value})


def test_systolic_must_be_above_diastolic():
    errors = vitals_errors({**NORMAL_VITALS, "bp_systolic": 80, "bp_diastolic": 90})
    assert "bp_systolic" in errors


def test_fever_is_plausible_but_abnormal():
    fever = {**NORMAL_VITALS, "temperature_c": Decimal("39.5")}
    assert vitals_errors(fever) == {}
    assert is_abnormal(fever)
