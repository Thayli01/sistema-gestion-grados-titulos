"""Inicio de sesión y POST con CSRF detrás del proxy, configurado como en el despliegue
(T019; research R16).

El proxy termina HTTPS y reenvía `X-Forwarded-Proto: https`, el `Host` original y las cookies.
Se usa un dominio ficticio (`grados.ejemplo.test`).
"""

import pytest

from modulos.identidad.infraestructura.modelos import Rol

from .sesion_utiles import CLAVE

ORIGEN = "https://grados.ejemplo.test"
HOST = "grados.ejemplo.test"
PROXY = {"HTTP_X_FORWARDED_PROTO": "https", "HTTP_HOST": HOST}

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def despliegue(settings):
    settings.ALLOWED_HOSTS = [HOST]
    settings.CSRF_TRUSTED_ORIGINS = [ORIGEN]
    settings.SESSION_COOKIE_SECURE = True
    settings.CSRF_COOKIE_SECURE = True
    assert settings.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")


def obtener_token(cliente) -> str:
    respuesta = cliente.get("/api/v1/auth/sesion", **PROXY)
    assert respuesta.status_code == 401
    assert respuesta.cookies["csrftoken"]["secure"] is True
    return str(respuesta.cookies["csrftoken"].value)


def login(cliente, usuario, origen=ORIGEN, **extra):
    cabeceras = {**PROXY, "HTTP_X_CSRFTOKEN": obtener_token(cliente), **extra}
    if origen:
        cabeceras["HTTP_ORIGIN"] = origen
    return cliente.post("/api/v1/auth/login", {"usuario": usuario.dni, "clave": CLAVE},
                        format="json", **cabeceras)


def test_login_y_post_con_csrf_por_https_detras_del_proxy(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    respuesta = login(cliente, usuario)
    assert respuesta.status_code == 200
    assert respuesta.cookies["sessionid"]["secure"] is True
    assert respuesta.cookies["sessionid"]["samesite"] == "Lax"

    sesion = cliente.get("/api/v1/auth/sesion", **PROXY)
    assert sesion.status_code == 200
    salida = cliente.post("/api/v1/auth/logout", **PROXY, HTTP_ORIGIN=ORIGEN,
                          HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)
    assert salida.status_code == 204


def test_origen_ajeno_es_rechazado(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    assert login(cliente, usuario, origen="https://sitio-ajeno.ejemplo.test").status_code == 403


def test_por_https_sin_origin_ni_referer_es_rechazado(cliente, crear_usuario, escuela):
    """Con HTTPS, Django exige Origin o Referer del mismo sitio además del token."""
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    assert login(cliente, usuario, origen=None).status_code == 403
    respuesta = login(cliente, usuario, origen=None, HTTP_REFERER=f"{ORIGEN}/ingresar")
    assert respuesta.status_code == 200


def test_host_no_permitido_es_rechazado(cliente, crear_usuario, escuela):
    usuario = crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": escuela})
    respuesta = cliente.get("/api/v1/auth/sesion", HTTP_X_FORWARDED_PROTO="https",
                            HTTP_HOST="otro.ejemplo.test")
    assert respuesta.status_code == 400
    assert usuario.pk  # el usuario existe; el rechazo es por el Host
