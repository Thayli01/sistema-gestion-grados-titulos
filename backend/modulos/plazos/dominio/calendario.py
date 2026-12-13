"""Calendario de días hábiles (T039; research R6; FR-023; SC-004). Python puro.

- Día hábil: de lunes a viernes, salvo los días no laborables que recibe el calendario (los que
  el administrador registra en catálogos, de cualquier alcance).
- DIAS_HABILES: el vencimiento es el N-ésimo día hábil **posterior** a la fecha del evento (el
  día del evento no cuenta), a las 23:59:59 hora de Lima (decisión del 2026-12-12). La fecha del
  evento se toma en hora de Lima.
- HORAS: horas corridas desde el evento (R6). Los Art. 35 y 37 no dicen si las 48 horas son
  corridas o hábiles (spec, aspecto 8): el resultado se marca como pendiente de validación.
- MESES: unidad válida de `ParametroPlazo`, pero **sin regla de cálculo aprobada** (R6 no la
  define; afecta al Art. 46, spec, aspecto 7). Se rechaza con un error explícito; no se asume
  ninguna regla.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from modulos.compartido.dominio.errores import ReglaNegocioViolada

ZONA_LIMA = ZoneInfo("America/Lima")
FIN_DEL_DIA = time(23, 59, 59)
AVISO_HORAS = (
    "Plazo en horas calculado como horas corridas. Pendiente de validación: los Art. 35 y 37 no "
    "indican si son horas corridas o hábiles (spec, aspecto 8)."
)


class UnidadPlazo(StrEnum):
    DIAS_HABILES = "DIAS_HABILES"
    HORAS = "HORAS"
    MESES = "MESES"


@dataclass(frozen=True)
class Vencimiento:
    fecha_hora: datetime
    pendiente_validacion: bool = False
    aviso: str | None = None


def _unidad(unidad: UnidadPlazo | str) -> UnidadPlazo:
    try:
        return UnidadPlazo(unidad)
    except ValueError:
        raise ReglaNegocioViolada(
            f"Unidad de plazo desconocida: {unidad}.", codigo="UNIDAD_PLAZO_NO_SOPORTADA"
        ) from None


def _validar_cantidad(cantidad: int) -> None:
    if cantidad < 1:
        raise ReglaNegocioViolada(
            "La cantidad de un plazo debe ser mayor que cero.", codigo="CANTIDAD_PLAZO_INVALIDA"
        )


class CalendarioHabil:
    def __init__(self, dias_no_laborables: Iterable[date], zona: ZoneInfo = ZONA_LIMA) -> None:
        self._no_laborables = frozenset(dias_no_laborables)
        self._zona = zona

    def es_habil(self, dia: date) -> bool:
        return dia.weekday() < 5 and dia not in self._no_laborables

    def sumar_dias_habiles(self, desde: date, cantidad: int) -> date:
        """El `cantidad`-ésimo día hábil posterior a `desde` (que no cuenta)."""
        _validar_cantidad(cantidad)
        dia, faltan = desde, cantidad
        while faltan:
            dia += timedelta(days=1)
            if self.es_habil(dia):
                faltan -= 1
        return dia

    def vencimiento(
        self, evento: datetime, cantidad: int, unidad: UnidadPlazo | str
    ) -> Vencimiento:
        if evento.tzinfo is None or evento.utcoffset() is None:
            raise ValueError("La fecha y hora del evento debe tener zona horaria.")
        unidad = _unidad(unidad)
        _validar_cantidad(cantidad)
        if unidad is UnidadPlazo.DIAS_HABILES:
            dia = self.sumar_dias_habiles(evento.astimezone(self._zona).date(), cantidad)
            return Vencimiento(datetime.combine(dia, FIN_DEL_DIA, tzinfo=self._zona))
        if unidad is UnidadPlazo.HORAS:
            return Vencimiento(
                evento + timedelta(hours=cantidad), pendiente_validacion=True, aviso=AVISO_HORAS
            )
        raise ReglaNegocioViolada(
            "Los plazos en MESES no se calculan: su regla de cómputo no está aprobada "
            "(research R6; spec, aspecto 7).",
            codigo="UNIDAD_PLAZO_NO_SOPORTADA",
        )
