"""JWT authentication and role-based permission checks."""

import logging

from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from hospital.domain.roles import has_permission
from hospital.logging_utils import set_user_context

security = logging.getLogger("hospital.security")


class LoggingJWTAuthentication(JWTAuthentication):
    """JWT auth that also adds the user to the logs and logs bad tokens."""

    def authenticate(self, request):
        try:
            result = super().authenticate(request)
        except (InvalidToken, AuthenticationFailed) as exc:
            security.warning("auth.token_invalid", extra={"path": request.path, "reason": exc.default_code})
            raise
        if result is not None:
            user, _token = result
            set_user_context(user.id, user.role)
        return result


class RolePermission(BasePermission):
    """Each view sets required_permissions per HTTP method; methods not listed are denied."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False  # DRF turns this into 401 for anonymous users
        method = "GET" if request.method == "HEAD" else request.method
        # user.role comes from the DB on every request, so role changes apply immediately
        required = getattr(view, "required_permissions", {}).get(method)
        allowed = required is not None and has_permission(user.role, required)
        if not allowed:
            security.warning(
                "auth.permission_denied",
                extra={
                    "required_permission": str(required) if required else None,
                    "method": method,
                    "path": request.path,
                },
            )
        return allowed
