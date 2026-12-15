"""Última ejecución de una tarea periódica (T166; `/admin/tareas/{tarea}/ultima-ejecucion`).

`advertencia` es verdadero si no hay una ejecución exitosa dentro del umbral de la tarea
(3 horas para revisar-plazos).
"""

from datetime import timedelta
from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.compartido.dominio.errores import NoEncontrado
from modulos.expedientes.api.vistas import respuestas
from modulos.identidad.dominio.permisos import Accion

from ..infraestructura.fecha_fijada import obtener_reloj
from ..infraestructura.modelos import EjecucionTarea
from ..infraestructura.tareas import UMBRAL_HORAS

TAREAS = {
    "revisar-plazos": EjecucionTarea.Tarea.REVISAR_PLAZOS,
    "respaldar": EjecucionTarea.Tarea.RESPALDAR,
    "restaurar": EjecucionTarea.Tarea.RESTAURAR,
}


def _ejecucion(e: EjecucionTarea | None) -> dict[str, Any] | None:
    if e is None:
        return None
    return {
        "tarea": e.tarea, "inicio": e.inicio.isoformat(),
        "fin": e.fin.isoformat() if e.fin else None, "estado": e.estado,
        "alertas_registradas": e.alertas_registradas,
        "notificaciones_creadas": e.notificaciones_creadas,
        "detalle": e.detalle, "error": e.error or None,
    }


class UltimaEjecucionVista(APIView):
    accion = Accion.ADMINISTRAR_CATALOGOS

    @extend_schema(tags=["Administración"], responses=respuestas(200, 403))
    def get(self, request: Request, tarea: str) -> Response:
        clave = TAREAS.get(tarea)
        if clave is None:
            raise NoEncontrado("La tarea no existe.")
        ejecuciones = EjecucionTarea.objects.filter(tarea=clave).exclude(
            estado=EjecucionTarea.Estado.EN_CURSO
        )
        ultima = ejecuciones.order_by("-inicio").first()
        exitosa = (
            ejecuciones.filter(estado=EjecucionTarea.Estado.EXITOSA).order_by("-inicio").first()
        )
        umbral = UMBRAL_HORAS.get(clave)
        advertencia = umbral is not None and (
            exitosa is None
            or exitosa.inicio < obtener_reloj().ahora() - timedelta(hours=umbral)
        )
        return Response({
            "ultima": _ejecucion(ultima), "ultima_exitosa": _ejecucion(exitosa),
            "advertencia": advertencia,
        })
