"""Django settings. Environment-specific values come from env vars (see .env.example)."""

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).lower() in {"1", "true", "yes"}


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me-in-production")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,0.0.0.0,backend").split(",")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "hospital",
]

MIDDLEWARE = [
    "hospital.logging_utils.RequestContextMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# --- Database -----------------------------------------------------------------
# Postgres in docker-compose, SQLite for tests and quick local runs
if os.environ.get("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ["POSTGRES_DB"],
            "USER": os.environ.get("POSTGRES_USER", "hospital"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "db"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_USER_MODEL = "hospital.User"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- REST framework -----------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "hospital.api.permissions.LoggingJWTAuthentication",
    ],
    # Deny by default: every view must declare what it requires (see ProtectedView).
    "DEFAULT_PERMISSION_CLASSES": [
        "hospital.api.permissions.RolePermission",
    ],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "hospital.api.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_RATES": {"login": os.environ.get("LOGIN_RATE_LIMIT", "10/minute")},
    # nginx is the one proxy in front of the backend; its X-Forwarded-For entry is the client's IP
    "NUM_PROXIES": 1,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.environ.get("JWT_ACCESS_MINUTES", "60"))),
    "AUTH_HEADER_TYPES": ("Bearer",),
    "ALGORITHM": "HS256",
    "SIGNING_KEY": os.environ.get("JWT_SIGNING_KEY", SECRET_KEY),
}

# --- Simulated slow endpoint ----------------------------------------------------
PATIENT_LIST_DELAY_MS = int(os.environ.get("PATIENT_LIST_DELAY_MS", "3000"))
# 0-1, share of requests that fail with 503
PATIENT_LIST_FAILURE_RATE = float(os.environ.get("PATIENT_LIST_FAILURE_RATE", "0"))

# --- Logging ------------------------------------------------------------------
# JSON lines to stdout
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_context": {"()": "hospital.logging_utils.RequestContextFilter"},
    },
    "formatters": {
        "json": {"()": "hospital.logging_utils.JsonFormatter"},
    },
    "handlers": {
        "stdout": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "filters": ["request_context"],
        },
    },
    "root": {"handlers": ["stdout"], "level": LOG_LEVEL},
    "loggers": {
        # send django's own logs through our JSON handler
        "django": {"handlers": [], "level": LOG_LEVEL, "propagate": True},
        # we log 5xx ourselves (http.unhandled_error, with request_id)
        "django.request": {"level": "CRITICAL"},
        "django.server": {"level": "WARNING"},
    },
}

# Keys for the encrypted columns (hospital/crypto.py). Docker creates them once and keeps
# them in the "keys" volume: losing them makes the encrypted data unreadable.
FIELD_ENCRYPTION_KEYS = [
    key.strip() for key in os.environ.get("FIELD_ENCRYPTION_KEYS", "").split(",") if key.strip()
]
BLIND_INDEX_KEY = os.environ.get("BLIND_INDEX_KEY", "")

# don't run with the demo keys outside debug
if not DEBUG and (SECRET_KEY.startswith("dev-only") or not FIELD_ENCRYPTION_KEYS or not BLIND_INDEX_KEY):
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "Set DJANGO_SECRET_KEY, JWT_SIGNING_KEY, FIELD_ENCRYPTION_KEYS and BLIND_INDEX_KEY "
        "when DJANGO_DEBUG is false"
    )

# local development and tests only: fixed keys, so a local database stays readable
if not FIELD_ENCRYPTION_KEYS:
    FIELD_ENCRYPTION_KEYS = ["CJhbSK1vTgDxLpqEd8vktCcgrDPc7dBtji9WTnx_dMU="]
if not BLIND_INDEX_KEY:
    BLIND_INDEX_KEY = "dev-only-blind-index-key"
