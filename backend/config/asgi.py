"""Punto de entrada ASGI (no se usa en el despliegue actual; convención de Django)."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE", f"config.settings.{os.environ.get('ENTORNO', 'produccion')}"
)

application = get_asgi_application()
