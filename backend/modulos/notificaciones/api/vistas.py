"""Bandeja de notificaciones del usuario autenticado (T048; contrato `/notificaciones`).

Cada persona ve solo las suyas, con cualquier rol activo; marcar como leída se audita.
"""

from typing import Any
from uuid import UUID

from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.compartido.dominio.errores import NoEncontrado
from modulos.expedientes.api.vistas import respuestas

from ..infraestructura.modelos import Notificacion

LIMITE = 100


def _notificacion(n: Notificacion) -> dict[str, Any]:
    return {
        "id": str(n.id),
        "tipo": n.tipo,
        "mensaje": n.mensaje,
        "expediente_id": str(n.expediente_id) if n.expediente_id else None,
        "creada_en": n.creada_en.isoformat(),
        "leida_en": n.leida_en.isoformat() if n.leida_en else None,
    }


class NotificacionesVista(APIView):
    @extend_schema(
        tags=["Notificaciones"],
        parameters=[OpenApiParameter("no_leidas", bool, required=False)],
        responses=respuestas(200),
    )
    def get(self, request: Request) -> Response:
        consulta = Notificacion.objects.filter(destinatario_id=request.user.pk)
        if request.query_params.get("no_leidas") in ("true", "1"):
            consulta = consulta.filter(leida_en__isnull=True)
        return Response([_notificacion(n) for n in consulta.order_by("-creada_en")[:LIMITE]])


class LeerNotificacionVista(APIView):
    @extend_schema(tags=["Notificaciones"], request=None, responses=respuestas(204, 404))
    def post(self, request: Request, id: UUID) -> Response:
        actualizadas = Notificacion.objects.filter(
            id=id, destinatario_id=request.user.pk
        ).exclude(leida_en__isnull=False)
        if not actualizadas.update(leida_en=timezone.now()) and not Notificacion.objects.filter(
            id=id, destinatario_id=request.user.pk
        ).exists():
            raise NoEncontrado("La notificación no existe.")
        return Response(status=status.HTTP_204_NO_CONTENT)
