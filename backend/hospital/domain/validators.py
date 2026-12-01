"""Pure validation helpers with no Django or database dependency, so they are easy to unit test."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


def is_valid_israeli_id(value: str) -> bool:
    """
    Validate an Israeli ID number (Teudat Zehut) by its check digit.

    The ID is padded to 9 digits. Digits are multiplied alternately by 1 and 2,
    products above 9 have their digits summed, and the total must divide by 10.
    """
    if not value or not value.isdigit() or len(value) > 9:
        return False
    padded = value.zfill(9)
    total = 0
    for index, char in enumerate(padded):
        product = int(char) * (1 if index % 2 == 0 else 2)
        total += product - 9 if product > 9 else product
    return total % 10 == 0


def israeli_id_check_digit(first_eight: str) -> str:
    """Return the check digit that makes `first_eight` + digit a valid ID (used by the seed)."""
    for digit in "0123456789":
        if is_valid_israeli_id(first_eight + digit):
            return digit
    raise ValueError("no valid check digit")  # unreachable for 8 digits


def age_on(birth_date: date, today: date) -> int:
    """Age in whole years, counting a birthday only once it has been reached."""
    had_birthday = (today.month, today.day) >= (birth_date.month, birth_date.day)
    return today.year - birth_date.year - (0 if had_birthday else 1)


# Physiologically plausible ranges. Values outside are rejected as data-entry errors.
# Values inside but outside the "normal" band are stored and flagged as abnormal.
@dataclass(frozen=True)
class Range:
    low: Decimal
    high: Decimal

    def contains(self, value: Decimal) -> bool:
        return self.low <= value <= self.high


PLAUSIBLE = {
    "heart_rate": Range(Decimal(20), Decimal(250)),
    "bp_systolic": Range(Decimal(50), Decimal(260)),
    "bp_diastolic": Range(Decimal(20), Decimal(160)),
    "temperature_c": Range(Decimal("30.0"), Decimal("45.0")),
}

NORMAL = {
    "heart_rate": Range(Decimal(50), Decimal(110)),
    "bp_systolic": Range(Decimal(90), Decimal(140)),
    "bp_diastolic": Range(Decimal(60), Decimal(90)),
    "temperature_c": Range(Decimal("36.0"), Decimal("37.9")),
}


def vitals_errors(values: dict[str, Decimal]) -> dict[str, str]:
    """Return field -> message for every implausible value; empty when valid."""
    errors: dict[str, str] = {}
    for field, allowed in PLAUSIBLE.items():
        value = values.get(field)
        if value is not None and not allowed.contains(Decimal(value)):
            errors[field] = f"must be between {allowed.low} and {allowed.high}"
    systolic, diastolic = values.get("bp_systolic"), values.get("bp_diastolic")
    if systolic is not None and diastolic is not None and systolic <= diastolic:
        errors["bp_systolic"] = "systolic must be higher than diastolic"
    return errors


def is_abnormal(values: dict[str, Decimal]) -> bool:
    return any(
        values.get(field) is not None and not normal.contains(Decimal(values[field]))
        for field, normal in NORMAL.items()
    )
