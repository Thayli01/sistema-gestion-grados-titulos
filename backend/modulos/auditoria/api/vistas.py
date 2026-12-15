"""Consulta general de auditoría (T084; FR-027; research R10).

GET /auditoria: registros de toda la bitácora, del más reciente al más antiguo, con filtros por
usuario, acción y rango de fechas (zona de Lima). Exige `CONSULTAR_AUDITORIA` (hoy, solo
ADMINISTRADOR). Devuelve como máximo `LIMITE` registros; la propia consulta queda auditada.
No expone direcciones IP: la bitácora no las guarda.
"""

from datetime import datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.compartido.aplicacion.puertos import EventoAuditoria
from modulos.compartido.dominio.errores import ReglaNegocioViolada
from modulos.identidad.dominio.permisos import Accion

from ..infraestructura.auditor import AuditorPostgres
from ..infraestructura.modelos import RegistroAuditoria

LIMITE = 500
LIMA = ZoneInfo("America/Lima")


def _invalido(campo: str, mensaje: str) -> ReglaNegocioViolada:
    return ReglaNegocioViolada(
        "Revise los filtros de la consulta.", codigo="DATOS_INVALIDOS", campos={campo: [mensaje]}
    )


def _fecha(valor: str, campo: str) -> datetime:
    try:
        return datetime.combine(datetime.strptime(valor, "%Y-%m-%d").date(), time(), LIMA)
    except ValueError:
        raise _invalido(campo, "Use el formato AAAA-MM-DD.") from None


def _registro(r: RegistroAuditoria) -> dict[str, Any]:
    return {
        "fecha_hora": r.fecha_hora.isoformat(), "id": str(r.id),
        "usuario": str(r.usuario_id) if r.usuario_id else None,
        "rol_activo": r.rol_activo or None, "accion": r.accion, "entidad": r.entidad,
        "entidad_id": r.entidad_id, "resumen": r.resumen,
    }


class AuditoriaVista(APIView):
    accion = Accion.CONSULTAR_AUDITORIA

    @extend_schema(
        tags=["Auditoría"],
        responses={
            200: OpenApiResponse(description="OK"),
            400: OpenApiResponse(description="DATOS_INVALIDOS: filtro no válido"),
            403: OpenApiResponse(description="ACCESO_DENEGADO o ROL_ACTIVO_REQUERIDO"),
        },
    )
    def get(self, request: Request) -> Response:
        p = request.query_params
        consulta = RegistroAuditoria.objects.all()
        filtros: dict[str, str] = {}
        if p.get("usuario"):
            try:
                consulta = consulta.filter(usuario_id=UUID(p["usuario"]))
            except ValueError:
                raise _invalido("usuario", "Identificador no válido.") from None
            filtros["usuario"] = p["usuario"]
        if p.get("accion"):
            consulta = consulta.filter(accion=p["accion"].strip().upper())
            filtros["accion"] = p["accion"].strip().upper()
        if p.get("desde"):
            consulta = consulta.filter(fecha_hora__gte=_fecha(p["desde"], "desde"))
            filtros["desde"] = p["desde"]
        if p.get("hasta"):
            consulta = consulta.filter(
                fecha_hora__lt=_fecha(p["hasta"], "hasta") + timedelta(days=1)
            )
            filtros["hasta"] = p["hasta"]
        if "desde" in filtros and "hasta" in filtros and filtros["desde"] > filtros["hasta"]:
            raise _invalido("hasta", "La fecha final es anterior a la inicial.")
        registros = [_registro(r) for r in consulta.order_by("-fecha_hora")[:LIMITE]]
        asignacion = request.asignacion_activa  # type: ignore[attr-defined]
        AuditorPostgres().registrar(
            EventoAuditoria(
                accion="AUDITORIA_CONSULTADA", entidad="Auditoria", entidad_id="",
                rol_activo=str(asignacion.rol), usuario_id=request.user.pk,
                resumen={"filtros": filtros, "registros": len(registros)},
            )
        )
        return Response(registros)
