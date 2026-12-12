"""Configuración común a todos los entornos.

Todo valor sensible o dependiente del entorno se lee de variables de entorno (Constitución:
credenciales y claves fuera del código; `.env` no se versiona). Las cookies de sesión, CSRF y el
proxy se configuran en la fase fundacional (T036); el almacenamiento, en T026; la caché de
catálogos, en T030.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def variable(nombre: str, por_defecto: str | None = None) -> str:
    """Lee una variable de entorno.

    Si la variable no tiene valor por defecto, es obligatoria: falla al arrancar tanto si no
    existe como si está vacía (por ejemplo, `SECRET_KEY=` copiado de `.env.example`).
    """
    valor = os.environ.get(nombre) or por_defecto
    if valor is None:
        raise ImproperlyConfigured(f"Falta la variable de entorno {nombre}.")
    return valor


def lista(nombre: str, por_defecto: str = "") -> list[str]:
    """Lee una lista separada por comas."""
    return [v.strip() for v in variable(nombre, por_defecto).split(",") if v.strip()]


# Cada archivo de entorno (desarrollo, pruebas, produccion) fija ENTORNO; nunca se hereda.
ENTORNO = "base"

SECRET_KEY = variable("SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = lista("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = lista("CSRF_TRUSTED_ORIGINS", "http://localhost:8080")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    # Módulos del sistema (research R2: cada módulo de primer nivel es una aplicación)
    "modulos.compartido",
    "modulos.identidad",
    "modulos.catalogos",
    "modulos.expedientes",
    "modulos.bachiller",
    "modulos.titulacion",
    "modulos.plazos",
    "modulos.notificaciones",
    "modulos.auditoria",
    "modulos.integraciones",
    "modulos.mock_servicios",
    "demo",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": variable("POSTGRES_DB", "grados_titulos"),
        "USER": variable("POSTGRES_USER", "grados_titulos"),
        "PASSWORD": variable("POSTGRES_PASSWORD", ""),
        "HOST": variable("POSTGRES_HOST", "localhost"),
        "PORT": variable("POSTGRES_PORT", "5432"),
    }
}

# Redis: solo caché de catálogos (Principio VI; research R11). Se configura en T030.
REDIS_URL = variable("REDIS_URL", "redis://localhost:6379/0")

# Almacenamiento de documentos (research R9): "local" o "s3". Los adaptadores se crean en T026.
STORAGE_BACKEND = variable("STORAGE_BACKEND", "local")
if STORAGE_BACKEND not in {"local", "s3"}:
    raise ImproperlyConfigured("STORAGE_BACKEND debe ser 'local' o 's3'.")
DOCUMENTOS_DIR = variable("DOCUMENTOS_DIR", str(BASE_DIR / "media"))
S3_BUCKET = variable("S3_BUCKET", "")
S3_ENDPOINT_URL = variable("S3_ENDPOINT_URL", "")
S3_REGION = variable("S3_REGION", "")
S3_ACCESS_KEY_ID = variable("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = variable("S3_SECRET_ACCESS_KEY", "")

# Servicios externos simulados (research R12).
MOCK_SERVICIOS_URL = variable("MOCK_SERVICIOS_URL", "http://mock-servicios:8001")
MOCK_SERVICIOS_API_KEY = variable("MOCK_SERVICIOS_API_KEY", "")

LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Sistema de Gestión de Grados y Títulos (UNSCH)",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}
