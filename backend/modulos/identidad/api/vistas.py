"""Vistas de autenticación (T035; contracts/api-sistema.yaml, etiqueta Autenticación).

- POST /auth/login: pública, pero con CSRF (evita el inicio de sesión forzado desde otro sitio).
- GET /auth/sesion: entrega siempre la cookie `csrftoken` (también con 401), para que el
  frontend pueda enviar `X-CSRFToken` en el inicio de sesión.
- POST /auth/logout y PUT /auth/rol-activo: con sesión; DRF exige CSRF a toda solicitud
  autenticada por sesión que no sea de lectura.
"""

from typing import Any

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.identidad.aplicacion.casos_uso import (
    CambiarRolActivo,
    CerrarSesion,
    ConsultarSesion,
    EstadoSesion,
    IniciarSesion,
)
from modulos.identidad.dominio.permisos import Asignacion, acciones_de
from modulos.identidad.infraestructura.sesion import nombres_de_ambito

from .dependencias import caso
from .permisos import SoloSesion


class CredencialesSerializer(serializers.Serializer):
    usuario = serializers.CharField(max_length=254, trim_whitespace=True)
    clave = serializers.CharField(max_length=128, trim_whitespace=False)


class CambioRolSerializer(serializers.Serializer):
    asignacion_id = serializers.UUIDField()


def _asignacion(
    asignacion: Asignacion | None, nombres: tuple[dict[int, str], dict[int, str]]
) -> dict[str, Any] | None:
    if asignacion is None:
        return None
    facultades, escuelas = nombres
    return {
        "id": str(asignacion.id),
        "rol": asignacion.rol.value,
        "facultad": str(asignacion.facultad_id) if asignacion.facultad_id else None,
        "facultad_nombre": facultades.get(asignacion.facultad_id)
        if asignacion.facultad_id else None,
        "escuela": str(asignacion.escuela_id) if asignacion.escuela_id else None,
        "escuela_nombre": escuelas.get(asignacion.escuela_id)
        if asignacion.escuela_id else None,
        "vigente": asignacion.vigente,
    }


# Esquema publicado (T022): las respuestas que documenta contracts/api-sistema.yaml.
SESION = OpenApiResponse(description="Sesión: usuario, asignaciones y rol activo")


def _sesion(estado: EstadoSesion) -> dict[str, Any]:
    """La sesión con las acciones del rol activo: el frontend arma el menú solo con ellas; los
    permisos se calculan únicamente aquí (decisión del 2026-12-13)."""
    nombres = nombres_de_ambito(estado.asignaciones)
    activo = estado.rol_activo
    return {
        "usuario": {
            "id": str(estado.usuario.id),
            "nombre_completo": estado.usuario.nombre_completo,
        },
        "asignaciones": [_asignacion(a, nombres) for a in estado.asignaciones],
        "rol_activo": _asignacion(activo, nombres),
        "acciones": sorted(a.value for a in acciones_de(activo.rol)) if activo else [],
    }


@method_decorator(csrf_protect, name="dispatch")
class LoginVista(APIView):
    authentication_classes = ()
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Autenticación"], request=CredencialesSerializer,
        responses={200: SESION, 401: OpenApiResponse(description="Sin sesión válida")},
    )
    def post(self, request: Request) -> Response:
        datos = CredencialesSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        estado = caso(IniciarSesion, request._request).ejecutar(
            datos.validated_data["usuario"], datos.validated_data["clave"]
        )
        return Response(_sesion(estado))


class LogoutVista(APIView):
    permission_classes = [SoloSesion]

    @extend_schema(
        tags=["Autenticación"], request=None,
        responses={204: OpenApiResponse(description="Sesión cerrada")},
    )
    def post(self, request: Request) -> Response:
        caso(CerrarSesion, request._request).ejecutar()
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class SesionVista(APIView):
    permission_classes = [SoloSesion]

    @extend_schema(tags=["Autenticación"], responses={200: SESION})
    def get(self, request: Request) -> Response:
        return Response(_sesion(caso(ConsultarSesion, request._request).ejecutar()))


class RolActivoVista(APIView):
    permission_classes = [SoloSesion]

    @extend_schema(
        tags=["Autenticación"], request=CambioRolSerializer,
        responses={200: SESION, 403: OpenApiResponse(description="Asignación no vigente")},
    )
    def put(self, request: Request) -> Response:
        datos = CambioRolSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        estado = caso(CambiarRolActivo, request._request).ejecutar(
            datos.validated_data["asignacion_id"]
        )
        return Response(_sesion(estado))
