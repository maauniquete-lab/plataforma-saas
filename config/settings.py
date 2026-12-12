"""Configuración. Todo valor sensible llega por variables de entorno (ver SECURITY.md)."""
import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or (
    "solo-desarrollo-no-usar" if DEBUG or os.environ.get("PYTEST_VERSION") else None
)
if not SECRET_KEY:
    raise RuntimeError("Falta DJANGO_SECRET_KEY")
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",") if h]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "plataforma.identidad",
    "plataforma.organizacion",
    "plataforma.auditoria",
    "checador",
    "panel",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Debe ir después de AuthenticationMiddleware: fija la empresa desde la sesión del servidor.
    "plataforma.tenancy.middleware.EmpresaMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": [
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ]},
    }
]

DATABASES = {
    "default": dj_database_url.config(
        env="DATABASE_URL",
        default="postgres://app:app@localhost:5432/plataforma",
        conn_max_age=60,
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "identidad.Usuario"

PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-mx"
TIME_ZONE = "UTC"  # Todo se guarda en UTC; los cálculos usan la zona IANA del centro.
USE_I18N = True
USE_TZ = True

LOGIN_URL = "/panel/entrar/"
STATIC_URL = "static/"
# La PWA compilada (pwa/ → web/checar/) se sirve en /checar/ con WhiteNoise.
WHITENOISE_ROOT = BASE_DIR / "web"
WHITENOISE_INDEX_FILE = True
STATIC_ROOT = BASE_DIR / "staticfiles"

CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]
# Railway termina TLS en su borde y reenvía X-Forwarded-Proto.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# En pruebas el cliente usa HTTP; la redirección se prueba en el job `imagen` de CI.
SECURE_SSL_REDIRECT = not (DEBUG or os.environ.get("PYTEST_VERSION")) and os.environ.get("DJANGO_SSL_REDIRECT", "1") == "1"
SECURE_REDIRECT_EXEMPT = [r"^salud/$"]  # El chequeo de salud de Railway llega por HTTP interno.
SECURE_HSTS_SECONDS = 0 if DEBUG else int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_AGE = 60 * 60 * 12
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# PIN (§7). La llave HMAC nunca se comparte con POLARUS ni se reutiliza en otros entornos.
PIN_HMAC_SECRET = os.environ.get("PIN_HMAC_SECRET") or (SECRET_KEY + ":pin" if DEBUG or os.environ.get("PYTEST_VERSION") else None)
if not PIN_HMAC_SECRET:
    raise RuntimeError("Falta PIN_HMAC_SECRET")
# Parámetros mínimos recomendados por OWASP para Argon2id; se ajustan tras medir en Railway.
PIN_ARGON2 = {"time_cost": 2, "memory_cost": 19456, "parallelism": 1}

# Cifrado del secreto TOTP de los administradores (§73).
TOTP_ENCRYPTION_KEY = os.environ.get("TOTP_ENCRYPTION_KEY") or (SECRET_KEY + ":totp" if DEBUG or os.environ.get("PYTEST_VERSION") else None)
if not TOTP_ENCRYPTION_KEY:
    raise RuntimeError("Falta TOTP_ENCRYPTION_KEY")
EXIGIR_2FA_PROPIETARIO = True

# Llave RSA de sincronización sin conexión (ADR-0003). En desarrollo y pruebas se genera al arrancar.
SYNC_RSA_PRIVATE_KEY_PEM = os.environ.get("SYNC_RSA_PRIVATE_KEY_PEM", "").replace("\\n", "\n")
if not SYNC_RSA_PRIVATE_KEY_PEM:
    if not (DEBUG or os.environ.get("PYTEST_VERSION")):
        raise RuntimeError("Falta SYNC_RSA_PRIVATE_KEY_PEM")
    from cryptography.hazmat.primitives import serialization as _ser
    from cryptography.hazmat.primitives.asymmetric import rsa as _rsa

    SYNC_RSA_PRIVATE_KEY_PEM = (
        _rsa.generate_private_key(public_exponent=65537, key_size=2048)
        .private_bytes(_ser.Encoding.PEM, _ser.PrivateFormat.PKCS8, _ser.NoEncryption())
        .decode()
    )

VERSION_CONTRATO_NUCLEO = "CORE-0.2.0"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["consola"], "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO")},
}
