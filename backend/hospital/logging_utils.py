"""
Structured logging built on the standard library `logging` module.

- Every log line is one JSON object on stdout, ready for docker logs, ELK, Datadog and similar tools.
- A per-request context (request_id, user, role) is stored in contextvars and
  added to every record automatically, so code only logs what is specific
  to the event: `logger.info("medication.prescribed", extra={...})`.
- Never log passwords, tokens or identifying medical data (names, national IDs,
  diagnosis text). Use internal ids only.
"""

import json
import logging
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_user_id: ContextVar[int | None] = ContextVar("user_id", default=None)
_role: ContextVar[str | None] = ContextVar("role", default=None)

# Attributes every LogRecord has; anything else came from `extra=` and goes to JSON.
_STANDARD_ATTRS = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {
    "message",
    "asctime",
    "request_id",
    "user_id",
    "role",
}

request_logger = logging.getLogger("hospital.http")


def set_user_context(user_id: int | None, role: str | None) -> None:
    """Called once the request is authenticated (JWT is resolved inside DRF views)."""
    _user_id.set(user_id)
    _role.set(role)


def current_request_id() -> str | None:
    return _request_id.get()


class RequestContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id.get()
        record.user_id = _user_id.get()
        record.role = _role.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
            "user_id": getattr(record, "user_id", None),
            "role": getattr(record, "role", None),
        }
        entry.update(
            {key: value for key, value in vars(record).items() if key not in _STANDARD_ATTRS}
        )
        if record.exc_info:
            entry["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


class RequestContextMiddleware:
    """
    Assigns a request id (or reuses an incoming X-Request-ID), returns it in the
    response header, and writes one `http.request` line per request with its duration.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        tokens = (_request_id.set(request_id), _user_id.set(None), _role.set(None))
        started = time.perf_counter()
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = request_id
            request_logger.info(
                "http.request",
                extra={
                    "method": request.method,
                    "path": request.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000),
                },
            )
            return response
        finally:
            _request_id.reset(tokens[0])
            _user_id.reset(tokens[1])
            _role.reset(tokens[2])
