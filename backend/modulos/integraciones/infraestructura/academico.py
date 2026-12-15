"""Adaptador HTTP del registro académico simulado (T066)."""

from typing import Any

from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.integraciones.aplicacion.puertos import SituacionAcademica

from .cliente_http import MENSAJE, ClienteHttp, cliente_servicios_simulados


class RegistroAcademicoHttp:
    def __init__(self, cliente: ClienteHttp | None = None) -> None:
        self._cliente = cliente or cliente_servicios_simulados()

    def situacion(self, codigo: str) -> SituacionAcademica | None:
        datos: Any = self._cliente.obtener_json(f"/registro-academico/estudiantes/{codigo}")
        if datos is None:
            return None
        try:
            idioma = datos.get("idioma") or {}
            bachiller = datos.get("grado_bachiller") or {}
            return SituacionAcademica(
                codigo=str(datos["codigo"]),
                dni=str(datos["dni"]),
                escuela_codigo=str(datos["escuela_codigo"]),
                estudios_aprobados=bool(datos["estudios_aprobados"]),
                creditos_aprobados=int(datos["creditos_aprobados"]),
                creditos_requeridos=int(datos["creditos_requeridos"]),
                curso_trabajo_investigacion_aprobado=bool(
                    datos["curso_trabajo_investigacion_aprobado"]
                ),
                anio_primera_matricula=datos.get("anio_primera_matricula"),
                anio_culminacion=datos.get("anio_culminacion"),
                bachiller_obtenido=bool(bachiller.get("obtenido", False)),
                idioma_acreditado=bool(idioma.get("acreditado", False)),
                idioma_fuente=str(idioma.get("fuente", "NINGUNA")),
                idioma=str(idioma.get("idioma", "")),
            )
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise ServicioExternoNoDisponible(MENSAJE) from error
