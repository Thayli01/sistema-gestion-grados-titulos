"""Vistas de Mesa de Partes (T045; FR-006a, FR-006b; contracts/api-sistema.yaml).

Solo el rol activo MESA_PARTES (acción exclusiva REGISTRAR_RECEPCION_FISICA). El trámite no se
recibe: lo obtiene el caso de uso de la definición del procedimiento.
"""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.expedientes.aplicacion.casos_uso import ArchivoNuevo
from modulos.expedientes.aplicacion.recepcion import (
    ListarPendientesRecepcion,
    RegistrarRecepcionFisica,
)
from modulos.expedientes.infraestructura.composicion import caso
from modulos.identidad.dominio.permisos import Accion

from . import serializadores as s
from .vistas import actor, detalle, respuestas


class PendientesVista(APIView):
    accion = Accion.REGISTRAR_RECEPCION_FISICA

    @extend_schema(tags=["Mesa de Partes"], responses=respuestas(200, 403))
    def get(self, request: Request) -> Response:
        consulta = caso(ListarPendientesRecepcion)
        filas = consulta.ejecutar(actor(request))
        ahora = consulta.d.reloj.ahora()
        return Response([s.fila(f, ahora) for f in filas])


class RecepcionesVista(APIView):
    accion = Accion.REGISTRAR_RECEPCION_FISICA

    @extend_schema(
        tags=["Mesa de Partes"], request={"multipart/form-data": s.RecepcionSerializer},
        responses=respuestas(201, 400, 403, 404, 409, 503),
    )
    def post(self, request: Request) -> Response:
        datos = s.RecepcionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        v = datos.validated_data
        caso(RegistrarRecepcionFisica).ejecutar(
            actor(request), v["expediente_id"], v["numero_expediente_oficial"],
            v["fecha_oficial"], ArchivoNuevo(v["constancia"], v["constancia"].name),
            v.get("subproceso_id"),
        )
        return detalle(request, v["expediente_id"], status.HTTP_201_CREATED)
