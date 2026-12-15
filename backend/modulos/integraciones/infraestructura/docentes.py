"""Adaptador HTTP del servicio simulado de personal docente (T101; research R12;
contracts/mock-servicios.yaml). Es la fuente de verdad de la condición y la categoría del docente.

La antigüedad se calcula en años cumplidos a la fecha del sistema: para un contratado, desde el
inicio de su contrata ininterrumpida (Art. 20, 32); para un nombrado, desde su fecha de ingreso.
`activo` es aditivo al contrato; si falta, el docente se considera activo.
"""

from collections.abc import Callable
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.compartido.infraestructura.fecha_fijada import obtener_reloj
from modulos.integraciones.aplicacion.puertos import SituacionDocente

from .cliente_http import MENSAJE, ClienteHttp, cliente_servicios_simulados

LIMA = ZoneInfo("America/Lima")


def _hoy() -> date:
    return obtener_reloj().ahora().astimezone(LIMA).date()


def anios_cumplidos(desde: date, hasta: date) -> int:
    return max(0, hasta.year - desde.year - ((hasta.month, hasta.day) < (desde.month, desde.day)))


class PersonalDocenteHttp:
    def __init__(
        self, cliente: ClienteHttp | None = None, hoy: Callable[[], date] = _hoy
    ) -> None:
        self._cliente = cliente or cliente_servicios_simulados()
        self._hoy = hoy

    def situacion(self, dni: str) -> SituacionDocente | None:
        datos: Any = self._cliente.obtener_json(f"/personal/docentes/{dni}")
        if datos is None:
            return None
        try:
            condicion = str(datos["condicion"])
            inicio = (
                datos.get("contrato_ininterrumpido_desde")
                if condicion == "CONTRATADO"
                else datos["fecha_ingreso"]
            ) or datos["fecha_ingreso"]
            return SituacionDocente(
                dni=str(datos["dni"]),
                condicion=condicion,
                categoria=str(datos["categoria"]),
                antiguedad_anios=anios_cumplidos(date.fromisoformat(str(inicio)), self._hoy()),
                activo=bool(datos.get("activo", True)),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ServicioExternoNoDisponible(MENSAJE) from error
