"""Administración de catálogos (T083; FR-029; contracts/api-sistema.yaml, Administración).

GET, POST /admin/catalogos/{catalogo} y PUT /admin/catalogos/{catalogo}/{id}: facultades,
escuelas, requisitos, plazos y días no laborables. Exigen `ADMINISTRAR_CATALOGOS`. Las altas y
modificaciones invalidan la caché del catálogo y quedan auditadas; no afectan a los expedientes
en curso, que conservan sus parámetros congelados (research R5, R11).
"""

from collections.abc import Mapping
from typing import Any

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.compartido.aplicacion.puertos import EventoAuditoria
from modulos.compartido.dominio.errores import NoEncontrado
from modulos.identidad.dominio.permisos import Accion

from ..aplicacion.administracion import CATALOGOS, AdministrarCatalogos
from ..infraestructura.administracion import RepositorioAdminCatalogosOrm, listar

RESPUESTAS = {
    200: OpenApiResponse(description="OK"),
    201: OpenApiResponse(description="Creado"),
    400: OpenApiResponse(description="DATOS_INVALIDOS o CAMPO_NO_MODIFICABLE"),
    403: OpenApiResponse(description="ACCESO_DENEGADO o ROL_ACTIVO_REQUERIDO"),
    404: OpenApiResponse(description="NO_ENCONTRADO: catálogo o elemento desconocido"),
    409: OpenApiResponse(description="ELEMENTO_DUPLICADO"),
}


def _respuestas(*codigos: int) -> dict[int, OpenApiResponse]:
    return {c: RESPUESTAS[c] for c in codigos}


def _caso(request: Request) -> AdministrarCatalogos:
    asignacion = request.asignacion_activa  # type: ignore[attr-defined]

    def auditar(accion: str, catalogo: str, elemento_id: str, resumen: Mapping[str, Any]) -> None:
        AuditorPostgres().registrar(
            EventoAuditoria(
                accion=accion, entidad=f"Catalogo:{catalogo}", entidad_id=elemento_id,
                rol_activo=str(asignacion.rol), usuario_id=request.user.pk,
                resumen=dict(resumen),
            )
        )

    return AdministrarCatalogos(RepositorioAdminCatalogosOrm(), auditar)


class CatalogoVista(APIView):
    accion = Accion.ADMINISTRAR_CATALOGOS

    @extend_schema(tags=["Administración"], responses=_respuestas(200, 403, 404))
    def get(self, request: Request, catalogo: str) -> Response:
        if catalogo not in CATALOGOS:
            raise NoEncontrado("El catálogo no existe.")
        return Response(listar(catalogo))

    @extend_schema(
        tags=["Administración"], request=None, responses=_respuestas(201, 400, 403, 404, 409)
    )
    def post(self, request: Request, catalogo: str) -> Response:
        creado = _caso(request).crear(catalogo, dict(request.data))
        return Response(creado, status=status.HTTP_201_CREATED)


class ElementoCatalogoVista(APIView):
    accion = Accion.ADMINISTRAR_CATALOGOS

    @extend_schema(
        tags=["Administración"], request=None, responses=_respuestas(200, 400, 403, 404, 409)
    )
    def put(self, request: Request, catalogo: str, id: str) -> Response:
        return Response(_caso(request).actualizar(catalogo, id, dict(request.data)))
