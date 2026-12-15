"""Vistas de administración de usuarios y roles (T082; contracts/api-sistema.yaml, etiqueta
Administración).

Todas exigen un rol activo con `ADMINISTRAR_USUARIOS` (clase de permiso por defecto con
`accion`). La clave inicial solo se recibe: nunca se devuelve.
"""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.identidad.aplicacion.administracion import (
    AsignacionDetalle,
    AsignarRol,
    CrearUsuario,
    DatosUsuarioNuevo,
    ListarUsuarios,
    RevocarRol,
    SolicitudAsignacion,
    UsuarioAdmin,
    _CasoAdministracion,
)
from modulos.identidad.dominio.permisos import Accion, Rol
from modulos.identidad.infraestructura.administracion import (
    CatalogoAmbitoOrm,
    RepositorioAdministracionOrm,
    UnidadTrabajoDjango,
    ValidadorClaveDjango,
)


def _caso[Caso: _CasoAdministracion](clase: type[Caso]) -> Caso:
    return clase(
        RepositorioAdministracionOrm(), CatalogoAmbitoOrm(), ValidadorClaveDjango(),
        UnidadTrabajoDjango(), AuditorPostgres(),
    )


# --- Serializadores de entrada ----------------------------------------------------------------

class FiltroUsuariosSerializer(serializers.Serializer):
    buscar = serializers.CharField(required=False, allow_blank=True, max_length=100, default="")
    pagina = serializers.IntegerField(required=False, min_value=1, default=1)


class UsuarioNuevoSerializer(serializers.Serializer):
    dni = serializers.CharField(max_length=8)
    nombres = serializers.CharField(max_length=120)
    apellido_paterno = serializers.CharField(max_length=120)
    apellido_materno = serializers.CharField(max_length=120)
    correo = serializers.EmailField(max_length=254)
    clave = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class AsignacionNuevaSerializer(serializers.Serializer):
    rol = serializers.ChoiceField(choices=[r.value for r in Rol])
    facultad_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    escuela_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    codigo_estudiante = serializers.CharField(
        required=False, allow_null=True, max_length=20, trim_whitespace=True
    )


# --- Respuestas -------------------------------------------------------------------------------

def asignacion_json(a: AsignacionDetalle) -> dict[str, Any]:
    return {
        "id": str(a.id),
        "rol": a.rol.value,
        "facultad": str(a.facultad_id) if a.facultad_id else None,
        "facultad_nombre": a.facultad_nombre,
        "escuela": str(a.escuela_id) if a.escuela_id else None,
        "escuela_nombre": a.escuela_nombre,
        "vigente": a.vigente,
    }


def usuario_json(u: UsuarioAdmin) -> dict[str, Any]:
    return {
        "id": str(u.id),
        "dni": u.dni,
        "nombres": u.nombres,
        "apellido_paterno": u.apellido_paterno,
        "apellido_materno": u.apellido_materno,
        "correo": u.correo,
        "activo": u.activo,
        "asignaciones": [asignacion_json(a) for a in u.asignaciones],
        # Fichas registradas a mano: no verificadas con los servicios institucionales.
        "ficha_estudiante": {
            "codigo": u.estudiante.codigo,
            "escuela": str(u.estudiante.escuela_id),
            "escuela_nombre": u.estudiante.escuela_nombre,
            "verificada": False,
        } if u.estudiante else None,
        "ficha_docente": {
            "facultad": str(u.docente.facultad_id),
            "facultad_nombre": u.docente.facultad_nombre,
            "verificada": False,
        } if u.docente else None,
    }


PROHIBIDO = OpenApiResponse(description="ACCESO_DENEGADO o ROL_ACTIVO_REQUERIDO")
INVALIDO = OpenApiResponse(description="DATOS_INVALIDOS (lista en `campos`)")
NO_EXISTE = OpenApiResponse(description="NO_ENCONTRADO")


class UsuariosVista(APIView):
    accion = Accion.ADMINISTRAR_USUARIOS

    @extend_schema(
        tags=["Administración"],
        parameters=[
            OpenApiParameter("buscar", str, description="DNI, nombre, apellido o correo"),
            OpenApiParameter("pagina", int),
        ],
        responses={
            200: OpenApiResponse(description="Página de usuarios"), 400: INVALIDO,
            403: PROHIBIDO,
        },
    )
    def get(self, request: Request) -> Response:
        filtro = FiltroUsuariosSerializer(data=request.query_params)
        filtro.is_valid(raise_exception=True)
        pagina = _caso(ListarUsuarios).ejecutar(
            request.asignacion_activa, filtro.validated_data["buscar"],
            filtro.validated_data["pagina"],
        )
        return Response({
            "total": pagina.total,
            "resultados": [usuario_json(u) for u in pagina.resultados],
        })

    @extend_schema(
        tags=["Administración"], request=UsuarioNuevoSerializer,
        responses={
            201: OpenApiResponse(description="Usuario creado"), 400: INVALIDO, 403: PROHIBIDO,
        },
    )
    def post(self, request: Request) -> Response:
        datos = UsuarioNuevoSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        usuario = _caso(CrearUsuario).ejecutar(
            request.asignacion_activa, DatosUsuarioNuevo(**datos.validated_data)
        )
        return Response(usuario_json(usuario), status=status.HTTP_201_CREATED)


class RolesUsuarioVista(APIView):
    accion = Accion.ADMINISTRAR_USUARIOS

    @extend_schema(
        tags=["Administración"], request=AsignacionNuevaSerializer,
        responses={
            201: OpenApiResponse(description="Rol asignado"), 400: INVALIDO, 403: PROHIBIDO,
            404: NO_EXISTE, 409: OpenApiResponse(description="ASIGNACION_DUPLICADA"),
        },
    )
    def post(self, request: Request, id: UUID) -> Response:
        datos = AsignacionNuevaSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        v = datos.validated_data
        asignacion = _caso(AsignarRol).ejecutar(
            request.asignacion_activa, id,
            SolicitudAsignacion(
                rol=Rol(v["rol"]), facultad_id=v.get("facultad_id"),
                escuela_id=v.get("escuela_id"),
                codigo_estudiante=v.get("codigo_estudiante") or None,
            ),
        )
        return Response(asignacion_json(asignacion), status=status.HTTP_201_CREATED)


class RevocarAsignacionVista(APIView):
    accion = Accion.ADMINISTRAR_USUARIOS

    @extend_schema(
        tags=["Administración"], request=None,
        responses={
            200: OpenApiResponse(description="Revocada"), 403: PROHIBIDO, 404: NO_EXISTE,
            409: OpenApiResponse(description="ASIGNACION_NO_VIGENTE o ULTIMO_ADMINISTRADOR"),
        },
    )
    def post(self, request: Request, id: UUID) -> Response:
        asignacion = _caso(RevocarRol).ejecutar(request.asignacion_activa, id)
        return Response(asignacion_json(asignacion))
