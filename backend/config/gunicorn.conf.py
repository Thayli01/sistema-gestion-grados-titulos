"""Configuración de Gunicorn leída de variables de entorno (research R19).

Cada proceso síncrono abre una conexión a PostgreSQL: GUNICORN_WORKERS forma parte del
presupuesto de conexiones de research R19. No se activa el registro de accesos de Gunicorn,
que incluiría la dirección del cliente; el registro lo lleva el proxy sin IP (research R10).
"""

import os


def _entero(nombre: str, defecto: int, minimo: int = 1) -> int:
    valor = os.environ.get(nombre, "").strip()
    if not valor:
        return defecto
    try:
        numero = int(valor)
    except ValueError as error:
        raise ValueError(f"{nombre} debe ser un número entero; se recibió {valor!r}") from error
    if numero < minimo:
        raise ValueError(f"{nombre} debe ser mayor o igual que {minimo}; se recibió {numero}")
    return numero


# Puerto 8000 en Docker Compose; los servicios que fijan PORT (p. ej. Render) usan el suyo.
bind = f"0.0.0.0:{_entero('PORT', 8000)}"
workers = _entero("GUNICORN_WORKERS", 3)
# Tiempo máximo de una solicitud antes de reiniciar el proceso.
timeout = _entero("GUNICORN_TIMEOUT", 30)
# Al detener una réplica, tiempo para terminar las solicitudes en curso. Debe ser menor que el
# stop_grace_period del servicio en docker-compose.yml.
graceful_timeout = _entero("GUNICORN_GRACEFUL_TIMEOUT", 20)
errorlog = "-"
accesslog = None


def on_starting(server: object) -> None:
    """Antes de crear los procesos: la réplica no sirve si el rol de la aplicación o las
    migraciones no están listos (research R10, R19; modulos/compartido/infraestructura/arranque.py).
    No migra: las migraciones siguen siendo un paso aparte (`docker compose run --rm migrador`).
    """
    import django
    from django.db import connections

    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE", f"config.settings.{os.environ.get('ENTORNO', 'produccion')}"
    )
    django.setup()
    from modulos.compartido.infraestructura.arranque import problemas_de_arranque

    problemas = problemas_de_arranque()
    connections.close_all()  # ninguna conexión del proceso maestro pasa a los procesos hijos
    if problemas:
        raise SystemExit("La réplica no arranca: " + " ".join(problemas))
