"""Sesión, CSRF y rol activo (T018; FR-026a, FR-026b, FR-027; research R3, R4, R10).

La vista `VistaRecepcion` de este módulo es solo de prueba: declara la acción
REGISTRAR_RECEPCION_FISICA para comprobar la clase de permiso por defecto.
"""

import uuid

import pytest
from django.urls import include, path
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.identidad.dominio.permisos import Accion
from modulos.identidad.infraestructura.modelos import AsignacionRol, Rol

from .sesion_utiles import CLAVE, iniciar_sesion, token_csrf


class VistaRecepcion(APIView):
    accion = Accion.REGISTRAR_RECEPCION_FISICA

    def post(self, request):
        return Response({"rol": request.asignacion_activa.rol.value})


class VistaSinAccion(APIView):
    def get(self, request):
        return Response({"rol": request.asignacion_activa.rol.value})


urlpatterns = [
    path("api/v1/", include("modulos.identidad.api.urls")),
    path("api/v1/prueba/recepcion", VistaRecepcion.as_view()),
    path("api/v1/prueba/consulta", VistaSinAccion.as_view()),
]

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]


def auditoria(accion: str) -> list[RegistroAuditoria]:
    return list(RegistroAuditoria.objects.filter(accion=accion).order_by("fecha_hora"))


def cambiar_rol(cliente, asignacion_id, csrf=True):
    extra = {"HTTP_X_CSRFTOKEN": cliente.cookies["csrftoken"].value} if csrf else {}
    return cliente.put("/api/v1/auth/rol-activo", {"asignacion_id": str(asignacion_id)},
                       format="json", **extra)


def post_recepcion(cliente):
    return cliente.post("/api/v1/prueba/recepcion", {}, format="json",
                        HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)


# --- Inicio de sesión y cookies ---------------------------------------------------------------

def test_login_crea_sesion_con_cookie_httponly_samesite_lax(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    respuesta = iniciar_sesion(cliente, usuario)
    assert respuesta.status_code == 200
    cookie = respuesta.cookies["sessionid"]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    assert cookie["secure"] is True  # fuera del desarrollo local
    assert respuesta.cookies["csrftoken"]["httponly"] == ""  # el frontend la lee
    cuerpo = respuesta.json()
    assert cuerpo["usuario"]["id"] == str(usuario.pk)
    assert cuerpo["rol_activo"]["rol"] == "ESTUDIANTE"  # única asignación: rol activo directo
    assert "dni" not in str(cuerpo) and usuario.dni not in str(cuerpo)


def test_login_por_correo_sin_distinguir_mayusculas(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    respuesta = cliente.post(
        "/api/v1/auth/login", {"usuario": usuario.correo.upper(), "clave": CLAVE},
        format="json", HTTP_X_CSRFTOKEN=token_csrf(cliente),
    )
    assert respuesta.status_code == 200


def test_login_sin_token_csrf_es_rechazado(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    respuesta = cliente.post("/api/v1/auth/login", {"usuario": usuario.dni, "clave": CLAVE},
                             format="json")
    assert respuesta.status_code == 403
    assert "sessionid" not in respuesta.cookies
    assert cliente.get("/api/v1/auth/sesion").status_code == 401


def test_sesion_sin_login_responde_401_y_entrega_cookie_csrf(cliente):
    respuesta = cliente.get("/api/v1/auth/sesion")
    assert respuesta.status_code == 401
    assert respuesta.json()["codigo"] == "NO_AUTENTICADO"
    assert "csrftoken" in respuesta.cookies


@pytest.mark.parametrize("caso", ["clave", "usuario", "inactivo"])
def test_credenciales_invalidas_mismo_mensaje_y_auditado(cliente, crear_usuario, escuela, caso):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela},
                            activo=caso != "inactivo")
    identificador = "99999999" if caso == "usuario" else usuario.dni
    clave = "otra-clave" if caso == "clave" else CLAVE
    respuesta = cliente.post("/api/v1/auth/login", {"usuario": identificador, "clave": clave},
                             format="json", HTTP_X_CSRFTOKEN=token_csrf(cliente))
    assert respuesta.status_code == 401
    assert respuesta.json() == {"codigo": "CREDENCIALES_INVALIDAS",
                                "mensaje": "El usuario o la clave no son correctos."}
    [registro] = auditoria("LOGIN_FALLIDO")
    assert registro.usuario_id == (None if caso == "usuario" else usuario.pk)
    assert registro.resumen == {}  # nunca el DNI, el correo ni la clave escritos


def test_login_auditado_con_el_rol_activo(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    iniciar_sesion(cliente, usuario)
    [registro] = auditoria("LOGIN")
    assert (registro.usuario_id, registro.rol_activo) == (usuario.pk, "ESTUDIANTE")


# --- Rol activo ------------------------------------------------------------------------------

def test_con_varios_roles_no_hay_rol_activo_hasta_elegirlo(cliente, mesa_y_personal):
    respuesta = iniciar_sesion(cliente, mesa_y_personal)
    assert respuesta.json()["rol_activo"] is None
    assert len(respuesta.json()["asignaciones"]) == 2
    denegada = cliente.get("/api/v1/prueba/consulta")
    assert denegada.status_code == 403
    assert denegada.json()["codigo"] == "ROL_ACTIVO_REQUERIDO"
    assert auditoria("ACCESO_DENEGADO")[0].rol_activo == ""


def test_cambiar_rol_activo_a_un_rol_asignado_y_vigente(cliente, mesa_y_personal):
    iniciar_sesion(cliente, mesa_y_personal)
    mesa = mesa_y_personal.asignaciones.get(rol=Rol.MESA_PARTES)
    respuesta = cambiar_rol(cliente, mesa.pk)
    assert respuesta.status_code == 200
    assert respuesta.json()["rol_activo"] == {
        "id": str(mesa.pk), "rol": "MESA_PARTES", "facultad": str(mesa.facultad_id),
        "facultad_nombre": "Facultad Ficticia de Ingeniería", "escuela": None,
        "escuela_nombre": None, "vigente": True,
    }
    [registro] = auditoria("CAMBIO_ROL_ACTIVO")
    assert registro.rol_activo == "MESA_PARTES"
    assert registro.resumen == {"rol_anterior": ""}
    assert cliente.get("/api/v1/auth/sesion").json()["rol_activo"]["id"] == str(mesa.pk)


def test_cambiar_rol_sin_csrf_es_rechazado(cliente, mesa_y_personal):
    iniciar_sesion(cliente, mesa_y_personal)
    mesa = mesa_y_personal.asignaciones.get(rol=Rol.MESA_PARTES)
    assert cambiar_rol(cliente, mesa.pk, csrf=False).status_code == 403
    assert cliente.get("/api/v1/auth/sesion").json()["rol_activo"] is None


def test_no_acepta_asignaciones_ajenas_ni_no_vigentes(cliente, crear_usuario, mesa_y_personal,
                                                     facultad):
    iniciar_sesion(cliente, mesa_y_personal)
    ajena = AsignacionRol.objects.create(
        usuario=crear_usuario(), rol=Rol.DECANO, facultad=facultad
    )
    revocada = AsignacionRol.objects.create(
        usuario=mesa_y_personal, rol=Rol.DECANO, facultad=facultad, vigente=False
    )
    for asignacion_id in (ajena.pk, revocada.pk, uuid.uuid4()):
        respuesta = cambiar_rol(cliente, asignacion_id)
        assert respuesta.status_code == 403
        assert respuesta.json()["codigo"] == "ROL_NO_ASIGNADO"
    assert len(auditoria("ACCESO_DENEGADO")) == 3
    assert auditoria("CAMBIO_ROL_ACTIVO") == []


def test_mesa_de_partes_y_personal_administrativo_separados_por_rol_activo(
    cliente, mesa_y_personal
):
    """FR-026a, FR-026b: la misma persona registra la recepción solo con el rol Mesa de Partes."""
    iniciar_sesion(cliente, mesa_y_personal)
    mesa = mesa_y_personal.asignaciones.get(rol=Rol.MESA_PARTES)
    personal = mesa_y_personal.asignaciones.get(rol=Rol.PERSONAL_ADMINISTRATIVO)

    cambiar_rol(cliente, mesa.pk)
    assert post_recepcion(cliente).json() == {"rol": "MESA_PARTES"}

    cambiar_rol(cliente, personal.pk)
    denegada = post_recepcion(cliente)
    assert denegada.status_code == 403
    assert denegada.json()["codigo"] == "ACCESO_DENEGADO"
    [registro] = auditoria("ACCESO_DENEGADO")
    assert registro.rol_activo == "PERSONAL_ADMINISTRATIVO"
    assert registro.resumen == {"accion_solicitada": "REGISTRAR_RECEPCION_FISICA"}


def test_rol_activo_revocado_durante_la_sesion(cliente, crear_usuario, facultad):
    usuario = crear_usuario({"rol": Rol.MESA_PARTES, "facultad": facultad})
    iniciar_sesion(cliente, usuario)
    assert post_recepcion(cliente).status_code == 200
    AsignacionRol.objects.filter(usuario=usuario).update(vigente=False)
    respuesta = post_recepcion(cliente)
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "ROL_ACTIVO_REQUERIDO"
    assert cliente.get("/api/v1/auth/sesion").json()["rol_activo"] is None


def test_usuario_desactivado_pierde_la_sesion(cliente, crear_usuario, facultad):
    usuario = crear_usuario({"rol": Rol.MESA_PARTES, "facultad": facultad})
    iniciar_sesion(cliente, usuario)
    usuario.activo = False
    usuario.save()
    assert cliente.get("/api/v1/auth/sesion").status_code == 401
    assert post_recepcion(cliente).status_code == 401


def test_rutas_protegidas_sin_sesion_responden_401(cliente):
    token_csrf(cliente)
    assert post_recepcion(cliente).status_code == 401
    assert cliente.get("/api/v1/prueba/consulta").status_code == 401


# --- Cierre de sesión ------------------------------------------------------------------------

def test_logout_exige_csrf_cierra_la_sesion_y_se_audita(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    iniciar_sesion(cliente, usuario)
    assert cliente.post("/api/v1/auth/logout").status_code == 403
    respuesta = cliente.post("/api/v1/auth/logout",
                             HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)
    assert respuesta.status_code == 204
    assert cliente.get("/api/v1/auth/sesion").status_code == 401
    [registro] = auditoria("LOGOUT")
    assert (registro.usuario_id, registro.rol_activo) == (usuario.pk, "ESTUDIANTE")


def test_la_sesion_se_guarda_en_postgresql(cliente, crear_usuario, escuela):
    """Cualquier réplica la reconoce (research R19)."""
    from django.contrib.sessions.models import Session

    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    iniciar_sesion(cliente, usuario)
    datos = Session.objects.get(session_key=cliente.cookies["sessionid"].value).get_decoded()
    assert datos["_auth_user_id"] == str(usuario.pk)
    assert datos["rol_activo_id"] == str(usuario.asignaciones.get().pk)


def test_ningun_registro_de_auditoria_tiene_ip_ni_dni(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    iniciar_sesion(cliente, usuario, REMOTE_ADDR="10.20.30.40",
                   HTTP_X_FORWARDED_FOR="10.20.30.40")
    cliente.post("/api/v1/auth/logout", HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)
    for registro in RegistroAuditoria.objects.all():
        texto = str(registro.__dict__)
        assert "10.20.30.40" not in texto and usuario.dni not in texto
