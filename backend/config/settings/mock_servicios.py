"""Configuración del contenedor `mock-servicios` (T050; research R12).

Mismo código y misma imagen que el backend, pero solo sirve `config.urls_mock`. No abre
conexiones a PostgreSQL (no tiene modelos ni sesiones) y no lleva middleware de sesión ni CSRF.
Solo existe en desarrollo y pruebas.
"""

from .desarrollo import *  # noqa: F403

DEBUG = False
ROOT_URLCONF = "config.urls_mock"
ALLOWED_HOSTS = ["mock-servicios", "localhost", "127.0.0.1"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
