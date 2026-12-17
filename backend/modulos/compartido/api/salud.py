"""Comprobaciones de salud (T173; research R19, punto 6; contracts/api-sistema.yaml, Operación).

- `GET /api/v1/salud`: **preparación** para recibir solicitudes. Ejecuta una consulta mínima
  (`SELECT 1`) en PostgreSQL, la fuente de verdad: 200 `LISTO` si responde, 503 `NO_LISTO` si no.
  Redis no se comprueba: es solo caché de catálogos y el sistema funciona sin él (R11).
- `GET /api/v1/salud/proceso`: **disponibilidad** del proceso. 200 `ACTIVO` si el proceso de la
  aplicación atiende; no consulta PostgreSQL ni Redis. Si el proceso no atiende, no hay respuesta
  (la conexión falla o vence el tiempo de espera de quien consulta).

En un orquestador, `/salud/proceso` sería la sonda de vida y `/salud` la de preparación; en Docker
Compose, el healthcheck del servicio `backend` consulta `/salud`
(`modulos.compartido.infraestructura.sonda_salud`).

Ambas son públicas: sin autenticación (tampoco leen la sesión ni exigen CSRF), sin permisos y sin
auditoría. Solo devuelven `{"estado": ...}`: nunca versiones, nombres de servidor, réplica,
mensajes de error ni datos de la base. No se guardan en caché (`Cache-Control: no-store`).
"""

import logging

from django.db import DatabaseError, connections
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)

LISTO = "LISTO"
NO_LISTO = "NO_LISTO"
ACTIVO = "ACTIVO"


def _respuesta(estado: str, codigo: int = status.HTTP_200_OK) -> Response:
    respuesta = Response({"estado": estado}, status=codigo)
    respuesta["Cache-Control"] = "no-store"
    return respuesta


def base_de_datos_responde() -> bool:
    """Consulta mínima a PostgreSQL. Cualquier error de la base cuenta como «no responde»."""
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        # Solo el tipo de error, en el registro del servidor; nunca en la respuesta.
        logger.warning("Comprobación de salud: PostgreSQL no responde.", exc_info=False)
        return False
    return True


_ESTADO_PREPARACION = inline_serializer(
    "EstadoPreparacion", {"estado": serializers.ChoiceField(choices=[LISTO, NO_LISTO])}
)
_ESTADO_PROCESO = inline_serializer(
    "EstadoProceso", {"estado": serializers.ChoiceField(choices=[ACTIVO])}
)


class _Publica(APIView):
    authentication_classes = ()
    permission_classes = [AllowAny]


class SaludVista(_Publica):
    @extend_schema(
        tags=["Operación"], auth=[],
        responses={
            200: OpenApiResponse(_ESTADO_PREPARACION, description="Lista (LISTO)"),
            503: OpenApiResponse(
                _ESTADO_PREPARACION, description="PostgreSQL no disponible (NO_LISTO)"
            ),
        },
    )
    def get(self, request: Request) -> Response:
        if base_de_datos_responde():
            return _respuesta(LISTO)
        return _respuesta(NO_LISTO, status.HTTP_503_SERVICE_UNAVAILABLE)


class SaludProcesoVista(_Publica):
    @extend_schema(
        tags=["Operación"], auth=[],
        responses={
            200: OpenApiResponse(_ESTADO_PROCESO, description="El proceso atiende (ACTIVO)")
        },
    )
    def get(self, request: Request) -> Response:
        return _respuesta(ACTIVO)
