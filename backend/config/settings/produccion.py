"""Entorno de despliegue (demostración pública con datos ficticios; research R16).

No hay valores por defecto para secretos: si falta una variable obligatoria, el arranque falla.
La configuración de cookies seguras, CSRF y proxy se completa en T036.
"""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import DATABASES

ENTORNO = "produccion"
DEBUG = False

if not DATABASES["default"]["PASSWORD"]:
    raise ImproperlyConfigured("Falta la variable de entorno POSTGRES_PASSWORD.")
