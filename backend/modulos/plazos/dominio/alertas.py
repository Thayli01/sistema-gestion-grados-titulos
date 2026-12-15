"""Qué alerta de plazo corresponde a una etapa en un momento dado (FR-024, FR-025; research R7).

- VENCIDO: `vence` ya pasó y la etapa no está cerrada (la misma condición calculada que muestra
  "vencida", `esta_vencida`).
- POR_VENCER: faltan `umbral` días hábiles o menos para el día del vencimiento (2 por defecto).
Una etapa sin `vence` (regla sin evento de inicio validado, p. ej. spec, aspecto 3) no tiene
alertas. La decisión depende solo de la fecha y los datos, no de ejecuciones anteriores.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .calendario import CalendarioHabil

POR_VENCER, VENCIDO = "POR_VENCER", "VENCIDO"
UMBRAL_POR_VENCER = 2
ZONA_LIMA = ZoneInfo("America/Lima")


def dias_habiles_restantes(calendario: CalendarioHabil, desde: date, hasta: date) -> int:
    """Días hábiles d con desde < d <= hasta."""
    dia, cuenta = desde, 0
    while dia < hasta:
        dia += timedelta(days=1)
        if calendario.es_habil(dia):
            cuenta += 1
    return cuenta


def alerta_debida(
    vence: datetime | None,
    cerrada: bool,
    ahora: datetime,
    calendario: CalendarioHabil,
    umbral: int = UMBRAL_POR_VENCER,
) -> str | None:
    if vence is None or cerrada:
        return None
    if vence < ahora:
        return VENCIDO
    restantes = dias_habiles_restantes(
        calendario, ahora.astimezone(ZONA_LIMA).date(), vence.astimezone(ZONA_LIMA).date()
    )
    return POR_VENCER if restantes <= umbral else None
