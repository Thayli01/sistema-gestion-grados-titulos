"""Configuración común a todos los entornos.

Todo valor sensible o dependiente del entorno se lee de variables de entorno (Constitución:
credenciales y claves fuera del código; `.env` no se versiona). Las cookies de sesión, CSRF y el
proxy se configuran en T036; el almacenamiento, en T026; la caché de
catálogos, en T030.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from redis.backoff import NoBackoff
from redis.retry import Retry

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
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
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

# Rol con el que se conecta Django (research R10, R19):
# - "aplicacion": el rol de privilegios mínimos POSTGRES_APP_USER (no es superusuario ni
#   propietario: solo puede insertar y leer la auditoría). Lo usan las réplicas del backend.
# - "propietario": POSTGRES_USER, dueño de las tablas. Solo para `migrate`,
#   `preparar_rol_aplicacion` y el mantenimiento (servicio `migrador`); también en las pruebas
#   automatizadas, que crean su propia base.
# Sin DB_CONEXION, se usa "aplicacion" si POSTGRES_APP_USER está definido.
POSTGRES_APP_USER = variable("POSTGRES_APP_USER", "")
POSTGRES_APP_PASSWORD = variable("POSTGRES_APP_PASSWORD", "")
DB_CONEXION = variable("DB_CONEXION", "aplicacion" if POSTGRES_APP_USER else "propietario")
if DB_CONEXION not in {"aplicacion", "propietario"}:
    raise ImproperlyConfigured("DB_CONEXION debe ser 'aplicacion' o 'propietario'.")
if DB_CONEXION == "aplicacion" and not (POSTGRES_APP_USER and POSTGRES_APP_PASSWORD):
    raise ImproperlyConfigured(
        "Con DB_CONEXION=aplicacion faltan POSTGRES_APP_USER o POSTGRES_APP_PASSWORD."
    )

# Conexión por un pooler que identifica al proyecto en el usuario (`<rol>.<proyecto>`, p. ej. el
# pooler de Supabase en la demostración temporal). El rol de PostgreSQL sigue siendo `<rol>`.
POSTGRES_POOLER_PROYECTO = variable("POSTGRES_POOLER_PROYECTO", "")
_SUFIJO_USUARIO = f".{POSTGRES_POOLER_PROYECTO}" if POSTGRES_POOLER_PROYECTO else ""
# Modo SSL de libpq (p. ej. "require" con una base gestionada); vacío: el valor por defecto.
POSTGRES_SSLMODE = variable("POSTGRES_SSLMODE", "")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": variable("POSTGRES_DB", "grados_titulos"),
        "USER": (
            POSTGRES_APP_USER
            if DB_CONEXION == "aplicacion"
            else variable("POSTGRES_USER", "grados_titulos")
        ) + _SUFIJO_USUARIO,
        "PASSWORD": (
            POSTGRES_APP_PASSWORD
            if DB_CONEXION == "aplicacion"
            else variable("POSTGRES_PASSWORD", "")
        ),
        "HOST": variable("POSTGRES_HOST", "localhost"),
        "PORT": variable("POSTGRES_PORT", "5432"),
        # Conexiones persistentes con verificación antes de reutilizarlas (T174; research R19).
        # Cada proceso de Gunicorn mantiene una sola conexión: ver el presupuesto en
        # modulos/compartido/infraestructura/verificaciones.py.
        "CONN_MAX_AGE": int(variable("DB_CONN_MAX_AGE", "60")),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            # Segundos máximos para establecer la conexión (libpq `connect_timeout`). Sin él, si
            # PostgreSQL no responde, cada solicitud ocupa un proceso de Gunicorn hasta
            # GUNICORN_TIMEOUT y las comprobaciones de salud se acumulan (T173; research R19).
            "connect_timeout": int(variable("DB_CONNECT_TIMEOUT", "3")),
            **({"sslmode": POSTGRES_SSLMODE} if POSTGRES_SSLMODE else {}),
        },
    }
}

# Espera máxima, en segundos, por el bloqueo de un expediente (`SET LOCAL lock_timeout`). Lo
# aplica el repositorio de expedientes (T043) solo en las transacciones que bloquean; al
# superarse responde EXPEDIENTE_OCUPADO (research R19).
DB_LOCK_TIMEOUT = int(variable("DB_LOCK_TIMEOUT", "5"))

# Usuario propio con DNI y correo (data-model §1; T032).
AUTH_USER_MODEL = "identidad.Usuario"

# Validadores de la clave inicial que escribe el administrador, de `crear_administrador` y de la
# clave de demostración (decisión del 2026-12-13). Solo se guarda el hash.
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "OPTIONS": {
            "user_attributes": ("dni", "correo", "nombres", "apellido_paterno",
                                "apellido_materno"),
        },
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Sesiones (con el rol activo) en PostgreSQL, para que cualquier réplica del backend las
# reconozca (research R3, R19). Se declara aunque sea el valor por defecto de Django.
SESSION_ENGINE = "django.contrib.sessions.backends.db"

# Cookies, CSRF y proxy (T036; Constitución, Principio III; research R3, R16). El frontend y la
# API comparten origen detrás del proxy, así que las cookies son de primera parte: nunca
# SameSite=None. `Secure` en todos los entornos salvo el desarrollo local por HTTP
# (desarrollo.py). La cookie CSRF no es HttpOnly: el frontend la lee y la envía en `X-CSRFToken`.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
# El proxy termina HTTPS y lo indica en X-Forwarded-Proto; lo fija él, nunca el cliente
# (docker/proxy/nginx.conf). Django no usa X-Forwarded-Host: el proxy reenvía el Host original.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

# Redis: solo caché de catálogos (Principio VI; research R11; T030). Ninguna otra parte del
# sistema usa la caché: las sesiones van en PostgreSQL. Tiempos de espera cortos y sin
# reintentos, para que una caída de Redis no retrase las solicitudes: los catálogos se leen
# entonces de PostgreSQL (catalogos/infraestructura/cache.py).
REDIS_URL = variable("REDIS_URL", "redis://localhost:6379/0")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
        "TIMEOUT": 3600,  # TTL por defecto; el servicio de catálogos lo fija en cada clave
        "KEY_PREFIX": "gt",
        "OPTIONS": {
            "socket_connect_timeout": 0.5,
            "socket_timeout": 0.5,
            "retry_on_timeout": False,
            "retry": Retry(NoBackoff(), 0),
        },
    }
}

# Almacenamiento de documentos (research R9): "local" o "s3". Los adaptadores se crean en T026.
STORAGE_BACKEND = variable("STORAGE_BACKEND", "local")
if STORAGE_BACKEND not in {"local", "s3"}:
    raise ImproperlyConfigured("STORAGE_BACKEND debe ser 'local' o 's3'.")
DOCUMENTOS_DIR = variable("DOCUMENTOS_DIR", str(BASE_DIR / "media"))
# Tamaño máximo de un documento en MB (research R9; configurable).
DOCUMENTO_TAMANO_MAXIMO_MB = int(variable("DOCUMENTO_TAMANO_MAXIMO_MB", "10"))
S3_BUCKET = variable("S3_BUCKET", "")
S3_ENDPOINT_URL = variable("S3_ENDPOINT_URL", "")
S3_REGION = variable("S3_REGION", "")
S3_ACCESS_KEY_ID = variable("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = variable("S3_SECRET_ACCESS_KEY", "")
# "path" para servicios compatibles que lo exigen (p. ej. Supabase Storage); vacío: automático.
S3_ESTILO_DIRECCION = variable("S3_ESTILO_DIRECCION", "")
if S3_ESTILO_DIRECCION not in {"", "path", "virtual", "auto"}:
    raise ImproperlyConfigured("S3_ESTILO_DIRECCION debe ser 'path', 'virtual' o 'auto'.")

# Servicios externos simulados (research R12).
MOCK_SERVICIOS_URL = variable("MOCK_SERVICIOS_URL", "http://mock-servicios:8001")
MOCK_SERVICIOS_API_KEY = variable("MOCK_SERVICIOS_API_KEY", "")
# Token de POST /interno/tareas/revisar-plazos, para un programador externo (demostración en
# servicios sin tareas programadas; research R16, opción B). Vacío: la ruta responde 404.
TAREAS_INTERNAS_TOKEN = variable("TAREAS_INTERNAS_TOKEN", "")
# Tiempo máximo de espera de cada solicitud a un servicio externo (T049).
INTEGRACIONES_TIMEOUT_S = float(variable("INTEGRACIONES_TIMEOUT_S", "5"))

LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Formatos Problema y ProblemaValidacion de contracts/api-sistema.yaml (T028).
    "EXCEPTION_HANDLER": "modulos.compartido.api.excepciones.manejar_excepcion",
    # Solo sesión de Django (research R3): sin autenticación básica ni tokens.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    # Toda ruta exige sesión y rol activo vigente salvo las que lo declaran (T035).
    "DEFAULT_PERMISSION_CLASSES": ["modulos.identidad.api.permisos.PermisoRolActivo"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
    ],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Sistema de Gestión de Grados y Títulos (UNSCH)",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}
