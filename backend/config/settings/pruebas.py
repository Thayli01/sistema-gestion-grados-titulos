"""Entorno de pruebas automatizadas (local y CI).

La clave secreta tiene un valor por defecto solo para pruebas: nunca se usa fuera de ellas.
"""

import os

os.environ.setdefault("SECRET_KEY", "clave-solo-para-pruebas-automatizadas")

from .base import *  # noqa: E402, F403
from .base import CACHES, DATABASES  # noqa: E402

ENTORNO = "pruebas"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Sin conexiones persistentes en pruebas (research R19): cada prueba usa su propia conexión.
DATABASES["default"]["CONN_MAX_AGE"] = 0

# Las pruebas usan el mismo Redis que el desarrollo, con otro prefijo de claves: nunca leen ni
# borran las claves del entorno de desarrollo (tests/conftest.py borra solo las de "pruebas").
CACHES["default"]["KEY_PREFIX"] = "pruebas"
