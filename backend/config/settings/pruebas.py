"""Entorno de pruebas automatizadas (local y CI).

La clave secreta tiene un valor por defecto solo para pruebas: nunca se usa fuera de ellas.
"""

import os

os.environ.setdefault("SECRET_KEY", "clave-solo-para-pruebas-automatizadas")

from .base import *  # noqa: E402, F403

ENTORNO = "pruebas"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
