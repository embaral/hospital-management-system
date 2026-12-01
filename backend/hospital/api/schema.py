"""Tells drf-spectacular that our JWT authentication is a Bearer token (adds the Authorize button in Swagger)."""

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class LoggingJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "hospital.api.permissions.LoggingJWTAuthentication"
    name = "BearerAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
