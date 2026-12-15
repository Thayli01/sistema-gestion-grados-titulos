"""Ejecución de `revisar_plazos` dentro de la infraestructura común de tareas (T119; research R7):
bloqueo consultivo y registro en `EjecucionTarea`. La usan el comando del `programador` y la ruta
interna de la demostración en servicios sin tareas programadas (research R16, opción B).
"""

from datetime import datetime

from modulos.compartido.infraestructura.fecha_fijada import obtener_reloj
from modulos.compartido.infraestructura.modelos import EjecucionTarea
from modulos.compartido.infraestructura.tareas import ResultadoTarea, ejecutar_tarea
from modulos.expedientes.infraestructura.repositorios import CalendarioCatalogos
from modulos.plazos.aplicacion.revisar_plazos import RevisarPlazos
from modulos.plazos.dominio.alertas import ZONA_LIMA
from modulos.plazos.infraestructura.repositorio import RepositorioPlazosOrm


def _fecha(valor: datetime) -> str:
    return valor.astimezone(ZONA_LIMA).strftime("%d/%m/%Y %H:%M")


def revisar(ejecucion: EjecucionTarea) -> ResultadoTarea:
    resumen = RevisarPlazos(
        RepositorioPlazosOrm(ejecucion), CalendarioCatalogos().calendario(),
        obtener_reloj().ahora, _fecha,
    ).ejecutar()
    return ResultadoTarea(
        resumen.alertas_registradas, resumen.notificaciones_creadas, resumen.errores or []
    )


def ejecutar_revision() -> EjecucionTarea:
    return ejecutar_tarea(EjecucionTarea.Tarea.REVISAR_PLAZOS, revisar)
