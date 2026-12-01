"""All API errors use one format: {"error": {"code", "message", "details", "request_id"}}."""

import logging

from rest_framework import exceptions as drf_exceptions
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from hospital.domain import exceptions as domain
from hospital.logging_utils import current_request_id

logger = logging.getLogger("hospital.api")

_DOMAIN_STATUS = {
    domain.NotFoundError: status.HTTP_404_NOT_FOUND,
    domain.ConflictError: status.HTTP_409_CONFLICT,
    domain.ValidationError: status.HTTP_422_UNPROCESSABLE_ENTITY,
}


def _error(code: str, message: str, http_status: int, details=None, headers=None) -> Response:
    body = {"code": code, "message": message, "request_id": current_request_id()}
    if details:
        body["details"] = details
    return Response({"error": body}, status=http_status, headers=headers)


def api_exception_handler(exc, context):
    if isinstance(exc, domain.DomainError):
        return _error(exc.code, exc.message, _DOMAIN_STATUS.get(type(exc), 400))

    response = exception_handler(exc, context)
    if response is None:
        # unexpected error: stack trace goes to the log, not to the client
        logger.exception("http.unhandled_error")
        return _error("internal_error", "Something went wrong", 500)

    if isinstance(exc, drf_exceptions.ValidationError):
        return _error("validation_error", "Invalid input", 422, details=response.data)
    detail = response.data.get("detail", "") if isinstance(response.data, dict) else ""
    code = getattr(exc, "default_code", "error")
    # keep headers DRF set, e.g. WWW-Authenticate on 401
    return _error(code, str(detail), response.status_code, headers=dict(response.headers))
