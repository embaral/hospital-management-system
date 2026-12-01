"""
Roles and permissions.

Permissions, not roles, are what the rest of the code checks. Adding a role or
changing what a role may do is a one-line change in ROLE_PERMISSIONS, with no
edits elsewhere (Open/Closed principle).
"""

from enum import StrEnum


class Role(StrEnum):
    DOCTOR = "doctor"
    NURSE = "nurse"
    SECRETARY = "secretary"


class Permission(StrEnum):
    VIEW_PATIENTS = "view_patients"
    MANAGE_PATIENTS = "manage_patients"  # add / update / delete patients
    CHANGE_DIAGNOSIS = "change_diagnosis"
    RECORD_VITALS = "record_vitals"
    PRESCRIBE = "prescribe"
    ADMINISTER_MEDICATION = "administer_medication"
    RECORD_VISIT = "record_visit"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.DOCTOR: frozenset(
        {
            Permission.VIEW_PATIENTS,
            Permission.CHANGE_DIAGNOSIS,
            Permission.RECORD_VITALS,
            Permission.PRESCRIBE,
            Permission.ADMINISTER_MEDICATION,
            Permission.RECORD_VISIT,
        }
    ),
    Role.NURSE: frozenset(
        {
            Permission.VIEW_PATIENTS,
            Permission.RECORD_VITALS,
            Permission.ADMINISTER_MEDICATION,
        }
    ),
    Role.SECRETARY: frozenset(
        {
            Permission.VIEW_PATIENTS,
            Permission.MANAGE_PATIENTS,
        }
    ),
}


def permissions_for(role: str) -> frozenset[Permission]:
    """Permissions granted to a role; an unknown role gets none."""
    try:
        return ROLE_PERMISSIONS[Role(role)]
    except ValueError:
        return frozenset()


def has_permission(role: str, permission: Permission) -> bool:
    return permission in permissions_for(role)
