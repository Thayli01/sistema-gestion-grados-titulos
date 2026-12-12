"""Fija la fecha del sistema para simular el paso del tiempo (quickstart; T051).

Solo con ENTORNO=desarrollo. La fecha queda en la base de datos, así que la ven todas las
réplicas del backend y el programador (research R19).

    python manage.py fijar_fecha 2027-03-15            # ese día a las 12:00, hora de Lima
    python manage.py fijar_fecha 2027-03-15T09:30      # fecha y hora (hora de Lima)
    python manage.py fijar_fecha --quitar              # vuelve a la hora real
"""

from datetime import date, datetime, time
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from modulos.compartido.infraestructura.fecha_fijada import (
    fecha_fijable_habilitada,
    guardar_fecha_fijada,
)


def interpretar(texto: str) -> datetime:
    try:
        if "T" in texto or " " in texto:
            valor = datetime.fromisoformat(texto)
        else:
            # Solo la fecha: se usa el mediodía, para no quedar en el borde entre dos días.
            valor = datetime.combine(date.fromisoformat(texto), time(12, 0))
    except ValueError as error:
        raise CommandError(
            f"Fecha no válida: {texto!r}. Use AAAA-MM-DD o AAAA-MM-DDTHH:MM."
        ) from error
    if timezone.is_naive(valor):
        valor = timezone.make_aware(valor, timezone.get_default_timezone())
    return valor


class Command(BaseCommand):
    help = "Fija la fecha del sistema en desarrollo (o la quita con --quitar)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("fecha", nargs="?", help="AAAA-MM-DD o AAAA-MM-DDTHH:MM (hora de Lima)")
        parser.add_argument("--quitar", action="store_true", help="vuelve a la hora real")

    def handle(self, *args: Any, **opciones: Any) -> None:
        if not fecha_fijable_habilitada():
            raise CommandError("fijar_fecha solo funciona con ENTORNO=desarrollo.")
        if opciones["quitar"]:
            guardar_fecha_fijada(None)
            self.stdout.write("Fecha fijada eliminada: el sistema usa la hora real.")
            return
        if not opciones["fecha"]:
            raise CommandError("Indique la fecha (AAAA-MM-DD) o use --quitar.")
        valor = interpretar(opciones["fecha"])
        guardar_fecha_fijada(valor)
        local = timezone.localtime(valor)
        self.stdout.write(f"Fecha del sistema fijada en {local:%Y-%m-%d %H:%M} (hora de Lima).")
