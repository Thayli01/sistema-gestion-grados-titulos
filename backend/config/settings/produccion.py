"""Entorno de despliegue (demostración pública con datos ficticios; research R16).

No hay valores por defecto para secretos: si falta una variable obligatoria, el arranque falla.
Las cookies `Secure`, CSRF y el proxy se heredan de base.py (T036): HTTPS lo termina el proxy, y la
redirección de HTTP a HTTPS le corresponde a él en el despliegue (pendiente, research R16), no a
Django (SECURE_SSL_REDIRECT).
"""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import DATABASES, DB_CONEXION, S3_BUCKET, STORAGE_BACKEND

ENTORNO = "produccion"
DEBUG = False

# En el despliegue nunca se relaja la seguridad de las cookies (research R3, R16).
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# HSTS solo cuando todo el sitio se sirve por HTTPS (lo decide el despliegue); 0: desactivado.
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "0") or "0")

# Los datos ficticios nunca se cargan desde el servidor desplegado: la clave común de las cuentas
# de demostración no debe estar en su entorno (cargar_demo exige además ENTORNO=desarrollo).
if os.environ.get("DEMO_CLAVE_USUARIOS", "").strip():
    raise ImproperlyConfigured("DEMO_CLAVE_USUARIOS no debe definirse en produccion.")

# El rol de la conexión se elige siempre de forma explícita: las réplicas usan "aplicacion" y
# solo el servicio `migrador` usa "propietario" (research R10).
if not os.environ.get("DB_CONEXION", "").strip():
    raise ImproperlyConfigured("Falta DB_CONEXION: 'aplicacion' o 'propietario'.")
if not DATABASES["default"]["PASSWORD"]:
    falta = "POSTGRES_APP_PASSWORD" if DB_CONEXION == "aplicacion" else "POSTGRES_PASSWORD"
    raise ImproperlyConfigured(f"Falta la variable de entorno {falta}.")

# Los documentos nunca en almacenamiento efímero (research R9, R16; T027): con almacenamiento
# local, DOCUMENTOS_DIR debe indicarse (volumen persistente); con S3, el bucket.
if STORAGE_BACKEND == "local" and not os.environ.get("DOCUMENTOS_DIR", "").strip():
    raise ImproperlyConfigured(
        "Falta DOCUMENTOS_DIR: en produccion debe apuntar al volumen persistente de documentos."
    )
if STORAGE_BACKEND == "s3" and not S3_BUCKET:
    raise ImproperlyConfigured("Falta S3_BUCKET con STORAGE_BACKEND=s3.")
