"""Comprobaciones de salud (T170; research R19, punto 6). Requiere PostgreSQL.

- `GET /api/v1/salud`: 200 `LISTO` sin sesión; 503 `NO_LISTO` si PostgreSQL no responde
  (conexión simulada caída), sin mensajes de error; con Redis caído sigue en 200.
- `GET /api/v1/salud/proceso`: 200 `ACTIVO` sin consultar la base (también con la base caída).
- Ninguna respuesta incluye versiones, nombres de servidor, réplica ni datos de la base, ni crea
  registros de auditoría o sesiones.
- La sonda del healthcheck de Docker Compose (`sonda_salud`) termina bien solo con `LISTO`.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from unittest import mock

import pytest
from django.core.cache import caches
from django.db import OperationalError
from django.test import override_settings
from rest_framework.test import APIClient

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.compartido.api import salud
from modulos.compartido.infraestructura import sonda_salud

pytestmark = pytest.mark.django_db

SALUD = "/api/v1/salud"
PROCESO = "/api/v1/salud/proceso"
# Texto que imitaría un error real de conexión con datos de infraestructura: nunca debe aparecer.
DETALLE_SENSIBLE = 'connection to server at "postgres-interno" (10.0.0.7), port 5432 failed: clave'


class _ConexionCaida:
    """Conexión cuyo cursor falla como lo hace psycopg cuando PostgreSQL no responde."""

    def cursor(self) -> Any:
        raise OperationalError(DETALLE_SENSIBLE)


@contextmanager
def base_caida() -> Iterator[None]:
    with mock.patch.object(salud, "connections", {"default": _ConexionCaida()}):
        yield


@pytest.fixture
def cliente() -> APIClient:
    return APIClient(enforce_csrf_checks=True)


def _sin_detalles(respuesta: Any) -> None:
    """Solo `estado`; sin cookies, sin cabeceras de servidor y sin datos de la base."""
    assert set(respuesta.json()) == {"estado"}
    assert "Set-Cookie" not in respuesta.headers and not respuesta.cookies
    assert "Server" not in respuesta.headers and "X-Powered-By" not in respuesta.headers
    assert respuesta["Cache-Control"] == "no-store"
    contenido = respuesta.content.decode()
    for palabra in ("postgres", "10.0.0.7", "5432", "clave", "version", "replica", "host"):
        assert palabra not in contenido.lower()


def test_salud_lista_sin_sesion(cliente: APIClient) -> None:
    respuesta = cliente.get(SALUD)
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "LISTO"}
    _sin_detalles(respuesta)


def test_salud_consulta_postgresql(cliente: APIClient, django_assert_num_queries: Any) -> None:
    with django_assert_num_queries(1):
        assert cliente.get(SALUD).status_code == 200


def test_salud_no_lista_si_postgresql_no_responde(cliente: APIClient) -> None:
    with base_caida():
        respuesta = cliente.get(SALUD)
    assert respuesta.status_code == 503
    assert respuesta.json() == {"estado": "NO_LISTO"}
    _sin_detalles(respuesta)
    assert "connection" not in respuesta.content.decode()


def test_salud_sigue_lista_con_redis_caido(cliente: APIClient) -> None:
    redis_inaccesible = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": "redis://127.0.0.1:1/0",
            "OPTIONS": {"socket_connect_timeout": 0.2, "socket_timeout": 0.2},
        }
    }
    with override_settings(CACHES=redis_inaccesible):
        with pytest.raises(Exception):  # noqa: B017 - confirma que Redis está realmente caído
            caches["default"].get("cualquier-clave")
        respuesta = cliente.get(SALUD)
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "LISTO"}


def test_proceso_activo_sin_consultar_la_base(
    cliente: APIClient, django_assert_num_queries: Any
) -> None:
    with django_assert_num_queries(0):
        respuesta = cliente.get(PROCESO)
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ACTIVO"}
    _sin_detalles(respuesta)


def test_proceso_activo_con_la_base_caida(cliente: APIClient) -> None:
    with base_caida():
        respuesta = cliente.get(PROCESO)
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ACTIVO"}


def test_no_leen_la_sesion_ni_auditan(cliente: APIClient) -> None:
    # Una cookie de sesión inválida no provoca 401/403 ni consultas a la tabla de sesiones.
    cliente.cookies["sessionid"] = "sesion-inexistente"
    antes = RegistroAuditoria.objects.count()
    for ruta in (SALUD, PROCESO):
        assert cliente.get(ruta).status_code == 200
    with base_caida():
        assert cliente.get(SALUD).status_code == 503
    assert RegistroAuditoria.objects.count() == antes


@pytest.mark.parametrize("metodo", ["post", "put", "patch", "delete"])
def test_solo_admiten_get(cliente: APIClient, metodo: str) -> None:
    for ruta in (SALUD, PROCESO):
        assert getattr(cliente, metodo)(ruta).status_code == 405


# --- Sonda del healthcheck de Docker Compose -------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_sonda_termina_bien_con_el_servidor_listo(
    live_server: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALLOWED_HOSTS", "localhost")
    assert sonda_salud.lista(f"{live_server.url}{SALUD}") is True


@pytest.mark.django_db(transaction=True)
def test_sonda_falla_si_la_base_no_responde(
    live_server: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALLOWED_HOSTS", "localhost")
    with base_caida():
        assert sonda_salud.lista(f"{live_server.url}{SALUD}") is False


def test_sonda_falla_si_el_proceso_no_atiende() -> None:
    # Puerto 1: nadie escucha; equivale a un proceso detenido o que no responde.
    assert sonda_salud.lista("http://127.0.0.1:1/api/v1/salud") is False


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [("", "localhost"), ("*", "localhost"), (".ejemplo.test,otro", "ejemplo.test"),
     ("api.ejemplo.test, localhost", "api.ejemplo.test")],
)
def test_sonda_usa_un_host_permitido(
    valor: str, esperado: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALLOWED_HOSTS", valor)
    assert sonda_salud.nombre_host() == esperado
