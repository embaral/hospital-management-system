"""
Authentication and authorization for the API layer.

Each view declares which Permission each HTTP method needs:

    class PatientDetailView(APIView):
        required_permissions = {"GET": Permission.VIEW_PATIENTS, "DELETE": Permission.MANAGE_PATIENTS}

A single permission class (RolePermission) enforces it. Every denial is logged.
"""

import logging

from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from hospital.domain.roles import has_permission
from hospital.logging_utils import set_user_context

security = logging.getLogger("hospital.security")


class LoggingJWTAuthentication(JWTAuthentication):
    """JWT auth that adds the user to the log context and logs rejected tokens."""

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
    """
    Allows the request when the user's role grants the permission the view
    requires for this HTTP method. A method the view does not list is denied.

    The role is read from the database user on every request, not trusted from
    the token. A role change or a deactivated user takes effect immediately.
    """

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False  # DRF turns this into 401 for anonymous users
        required = getattr(view, "required_permissions", {}).get(request.method)
        allowed = required is not None and has_permission(user.role, required)
        if not allowed:
            security.warning(
                "auth.permission_denied",
                extra={
                    "required_permission": str(required) if required else None,
                    "method": request.method,
                    "path": request.path,
                },
            )
        return allowed
