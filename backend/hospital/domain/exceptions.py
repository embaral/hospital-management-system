"""
Domain errors raised by the service layer.

Services know nothing about HTTP. The API layer maps each error to a status
code in `hospital.api.exceptions`.
"""


class DomainError(Exception):
    """Base class for business-rule violations."""

    code = "domain_error"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    code = "not_found"


class ConflictError(DomainError):
    """The request is valid but clashes with the current state (e.g. duplicate ID)."""

    code = "conflict"


class ValidationError(DomainError):
    code = "validation_error"
