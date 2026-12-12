"""Punto de entrada WSGI (lo usa Gunicorn en el contenedor; research R16)."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE", f"config.settings.{os.environ.get('ENTORNO', 'produccion')}"
)

application = get_wsgi_application()
