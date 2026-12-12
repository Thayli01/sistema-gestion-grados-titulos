"""Entorno de desarrollo local."""

from .base import *  # noqa: F403

ENTORNO = "desarrollo"
DEBUG = True

# El desarrollo local se sirve por HTTP (http://localhost:8080): con `Secure`, el navegador no
# devolvería las cookies. Es la única excepción (research R16); nunca SameSite=None.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
