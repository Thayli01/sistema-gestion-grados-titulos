"""Adaptador HTTP del servicio simulado de originalidad (T101; research R12; FR-015, Art. 21).

Devuelve el porcentaje de similitud y la constancia del análisis. No califica el resultado: el
umbral lo fija el Reglamento de originalidad, que no está disponible (spec, aspecto 19).
"""

from typing import Any

from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.integraciones.aplicacion.puertos import AnalisisOriginalidad

from .cliente_http import MENSAJE, ClienteHttp, cliente_servicios_simulados


class OriginalidadHttp:
    def __init__(self, cliente: ClienteHttp | None = None) -> None:
        self._cliente = cliente or cliente_servicios_simulados()

    def analizar(self, contenido: bytes, nombre: str, tipo_trabajo: str) -> AnalisisOriginalidad:
        datos: Any = self._cliente.enviar_archivo(
            "/originalidad/analisis", {"tipo_trabajo": tipo_trabajo}, nombre, contenido
        )
        try:
            return AnalisisOriginalidad(
                analisis_id=str(datos["analisis_id"]),
                porcentaje_similitud=float(datos["porcentaje_similitud"]),
                constancia_url=str(datos["constancia_url"]),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ServicioExternoNoDisponible(MENSAJE) from error
