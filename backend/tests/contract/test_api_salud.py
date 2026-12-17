"""Comprobaciones de salud frente al contrato (T170; contracts/api-sistema.yaml, etiqueta
Operación). Requiere PostgreSQL.

Las respuestas reales de `/salud` (200 y 503) y `/salud/proceso` (200) tienen exactamente las
propiedades de `EstadoPreparacion` y `EstadoProceso`, con valores de su enumeración; ambas rutas
son públicas (`security: []`) y el esquema generado publica los mismos códigos de respuesta.
"""

from typing import Any
from unittest import mock

import pytest
from django.db import OperationalError
from rest_framework.test import APIClient

from modulos.compartido.api import salud

from .test_esquema_api import contrato, generado

pytestmark = pytest.mark.django_db


def esquema(nombre: str) -> dict[str, Any]:
    datos: dict[str, Any] = contrato()["components"]["schemas"][nombre]
    return datos


def operacion(ruta: str) -> dict[str, Any]:
    datos: dict[str, Any] = contrato()["paths"][ruta]["get"]
    return datos


def cumple(cuerpo: dict[str, Any], nombre: str) -> None:
    definicion = esquema(nombre)
    assert set(cuerpo) == set(definicion["properties"]) == set(definicion["required"])
    assert definicion.get("additionalProperties") is False
    assert cuerpo["estado"] in definicion["properties"]["estado"]["enum"]


class _ConexionCaida:
    def cursor(self) -> Any:
        raise OperationalError("PostgreSQL no responde")


def test_salud_cumple_el_contrato() -> None:
    cliente = APIClient()
    lista = cliente.get("/api/v1/salud")
    assert lista.status_code == 200
    cumple(lista.json(), "EstadoPreparacion")
    with mock.patch.object(salud, "connections", {"default": _ConexionCaida()}):
        no_lista = cliente.get("/api/v1/salud")
    assert no_lista.status_code == 503
    cumple(no_lista.json(), "EstadoPreparacion")
    assert set(operacion("/salud")["responses"]) == {"200", "503"}
    assert operacion("/salud")["security"] == []


def test_salud_proceso_cumple_el_contrato() -> None:
    respuesta = APIClient().get("/api/v1/salud/proceso")
    assert respuesta.status_code == 200
    cumple(respuesta.json(), "EstadoProceso")
    assert set(operacion("/salud/proceso")["responses"]) == {"200"}
    assert operacion("/salud/proceso")["security"] == []


def test_el_esquema_generado_publica_ambas_rutas_sin_autenticacion() -> None:
    rutas = generado()["paths"]
    assert set(rutas["/api/v1/salud"]) == {"get"}
    assert set(rutas["/api/v1/salud/proceso"]) == {"get"}
    assert set(rutas["/api/v1/salud"]["get"]["responses"]) == {"200", "503"}
    assert set(rutas["/api/v1/salud/proceso"]["get"]["responses"]) == {"200"}
    # Sin clases de autenticación, drf-spectacular no publica `security` (o lo deja vacío);
    # las rutas con sesión, en cambio, sí lo declaran.
    for ruta in ("/api/v1/salud", "/api/v1/salud/proceso"):
        assert rutas[ruta]["get"].get("security") in (None, [], [{}])
    assert rutas["/api/v1/auth/sesion"]["get"].get("security")
