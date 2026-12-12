"""Fecha fijada de desarrollo, leída de la base en cada consulta (T051; research R19)."""

from datetime import datetime

from django.conf import settings

from .modelos import FechaFijada
from .reloj import RelojFijable, RelojSistema


def fecha_fijable_habilitada() -> bool:
    return getattr(settings, "ENTORNO", "") == "desarrollo"


def leer_fecha_fijada() -> datetime | None:
    if not fecha_fijable_habilitada():
        return None
    fila = FechaFijada.objects.filter(id=1).only("fecha_hora").first()
    return fila.fecha_hora if fila else None


def guardar_fecha_fijada(fecha_hora: datetime | None) -> None:
    """Fija la fecha (o la quita con None). Solo en desarrollo."""
    if not fecha_fijable_habilitada():
        raise PermissionError("La fecha del sistema solo puede fijarse con ENTORNO=desarrollo.")
    if fecha_hora is None:
        FechaFijada.objects.filter(id=1).delete()
    else:
        FechaFijada.objects.update_or_create(id=1, defaults={"fecha_hora": fecha_hora})


def obtener_reloj() -> RelojFijable | RelojSistema:
    """Reloj del sistema: fijable en desarrollo; la hora real en cualquier otro entorno."""
    if fecha_fijable_habilitada():
        return RelojFijable(leer_fecha_fijada)
    return RelojSistema()
