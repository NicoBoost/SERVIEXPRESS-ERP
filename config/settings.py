import os
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "").strip()
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY debe configurarse en el entorno del proceso."
    )
DEBUG = os.getenv("DJANGO_DEBUG", "False").lower() == "true"
_email_verification_required = os.getenv(
    "ACCOUNT_EMAIL_VERIFICATION_REQUIRED",
    "True",
).strip().lower()
if _email_verification_required not in {"true", "false"}:
    raise ImproperlyConfigured(
        "ACCOUNT_EMAIL_VERIFICATION_REQUIRED debe ser 'True' o 'False'."
    )
ACCOUNT_EMAIL_VERIFICATION_REQUIRED = _email_verification_required == "true"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
if PUBLIC_BASE_URL:
    public_url = urlsplit(PUBLIC_BASE_URL)
    if (
        public_url.scheme not in {"http", "https"}
        or not public_url.hostname
        or public_url.username
        or public_url.password
        or public_url.query
        or public_url.fragment
    ):
        raise ImproperlyConfigured(
            "PUBLIC_BASE_URL debe ser un origen absoluto HTTP(S) sin credenciales, "
            "query ni fragmento."
        )
SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "False").lower() == "true"
SESSION_COOKIE_SECURE = os.getenv("DJANGO_SESSION_COOKIE_SECURE", "False").lower() == "true"
CSRF_COOKIE_SECURE = os.getenv("DJANGO_CSRF_COOKIE_SECURE", "False").lower() == "true"
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_SECURE_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = (
    os.getenv("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", "False").lower() == "true"
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.accounts",
    "apps.core",
    "apps.customers",
    "apps.staff",
    "apps.suppliers",
    "apps.inventory",
    "apps.bookings",
    "apps.workorders",
    "apps.purchasing",
    "apps.billing",
    "apps.reports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_MODE = os.getenv(
    "SERVIEXPRESS_DATABASE",
    "sqlite" if DEBUG else "oracle",
).strip().lower()

if DATABASE_MODE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
elif DATABASE_MODE == "oracle":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.oracle",
            "NAME": os.getenv("ORACLE_NAME", "localhost:1521/FREEPDB1"),
            "USER": os.getenv("ORACLE_USER", ""),
            "PASSWORD": os.getenv("ORACLE_PASSWORD", ""),
            "HOST": os.getenv("ORACLE_HOST", ""),
            "PORT": os.getenv("ORACLE_PORT", ""),
        }
    }
else:
    raise ValueError(
        "SERVIEXPRESS_DATABASE debe ser 'sqlite' u 'oracle'."
    )

_mongodb_enabled = os.getenv("MONGODB_ENABLED", "False").strip().lower()
if _mongodb_enabled not in {"true", "false"}:
    raise ImproperlyConfigured("MONGODB_ENABLED debe ser 'True' o 'False'.")
MONGODB_ENABLED = _mongodb_enabled == "true"
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/").strip()
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "serviexpress").strip()
try:
    MONGODB_SERVER_SELECTION_TIMEOUT_MS = int(
        os.getenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "5000")
    )
except ValueError as error:
    raise ImproperlyConfigured(
        "MONGODB_SERVER_SELECTION_TIMEOUT_MS debe ser un entero positivo."
    ) from error
if MONGODB_SERVER_SELECTION_TIMEOUT_MS <= 0:
    raise ImproperlyConfigured(
        "MONGODB_SERVER_SELECTION_TIMEOUT_MS debe ser un entero positivo."
    )
if MONGODB_ENABLED and (not MONGODB_URI or not MONGODB_DATABASE):
    raise ImproperlyConfigured(
        "MONGODB_URI y MONGODB_DATABASE son obligatorios cuando MongoDB está habilitado."
    )

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "").strip() or (
        "django.core.mail.backends.console.EmailBackend"
        if DEBUG
        else "django.core.mail.backends.smtp.EmailBackend"
    )
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "True").lower() == "true"
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "False").lower() == "true"
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "10"))
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    "SERVIEXPRESS <no-reply@localhost>" if DEBUG else "",
)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "require_debug_true": {
            "()": "django.utils.log.RequireDebugTrue",
        },
    },
    "handlers": {
        "accounts_console": {
            "class": "logging.StreamHandler",
            "level": "ERROR",
            "filters": ["require_debug_true"],
        },
    },
    "loggers": {
        "apps.accounts.services": {
            "handlers": ["accounts_console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}

if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ImproperlyConfigured(
        "EMAIL_USE_TLS y EMAIL_USE_SSL no pueden estar habilitados juntos."
    )

# En despliegue, configurar HTTPS y cookies seguras mediante variables de entorno.
