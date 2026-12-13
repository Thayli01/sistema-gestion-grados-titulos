"""Estados de una etapa y condición calculada de vencimiento (T041; data-model §3, `Etapa`;
FR-008, FR-025; research R5, R7). Python puro.

"Vencida" no es un estado ni un campo: es una condición calculada que nunca cambia
`Etapa.estado`, `Expediente.estado` ni `Subproceso.estado`.
"""

from datetime import datetime
from enum import StrEnum


class EstadoEtapa(StrEnum):
    PENDIENTE = "PENDIENTE"
    EN_CURSO = "EN_CURSO"
    OBSERVADA = "OBSERVADA"
    COMPLETADA = "COMPLETADA"
    ANULADA = "ANULADA"


CERRADAS = frozenset({EstadoEtapa.COMPLETADA, EstadoEtapa.ANULADA})


def esta_vencida(vence: datetime | None, estado: str, ahora: datetime) -> bool:
    """`vence < ahora` y la etapa no está COMPLETADA ni ANULADA. Sin `vence` (regla sin evento
    de inicio definido, p. ej. spec, aspecto 3) nunca está vencida."""
    if vence is None:
        return False
    return vence < ahora and EstadoEtapa(estado) not in CERRADAS
