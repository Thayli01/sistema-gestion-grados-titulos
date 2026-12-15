#!/bin/sh
# Inicio del servicio web de la demostración temporal en Render (render.yaml, dockerCommand).
# Los servicios externos simulados escuchan solo en 127.0.0.1:8001 dentro del contenedor; la API
# usa el puerto PORT que fija Render (config/gunicorn.conf.py). Docker Compose no usa este script.
set -eu
DJANGO_SETTINGS_MODULE=config.settings.mock_servicios gunicorn \
  --bind 127.0.0.1:8001 --workers "${MOCK_SERVICIOS_WORKERS:-1}" config.wsgi:application &
exec gunicorn --config config/gunicorn.conf.py config.wsgi:application
