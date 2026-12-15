"""Contrato de `mock_servicios` (T061): las respuestas de registro académico y pagos tienen
exactamente las propiedades de contracts/mock-servicios.yaml."""

import os
from functools import cache
from pathlib import Path
from typing import Any

import pytest
import yaml
from django.test import Client, override_settings

CONTRATO = (
    Path(__file__).resolve().parents[3]
    / "specs"
    / "001-gestion-grados-titulos"
    / "contracts"
    / "mock-servicios.yaml"
)
CLAVE = "clave-contrato"


@cache
def contrato() -> dict[str, Any]:
    ruta = (
        Path(os.environ["CONTRATO_API"]).with_name("mock-servicios.yaml")
        if "CONTRATO_API" in os.environ
        else CONTRATO
    )
    if not ruta.is_file():
        pytest.fail(f"No se encontró el contrato en {ruta}.")
    datos: dict[str, Any] = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    return datos


def propiedades(ruta: str) -> dict[str, Any]:
    esquema = contrato()["paths"][ruta]["get"]["responses"]["200"]["content"]["application/json"][
        "schema"
    ]
    return dict(esquema["properties"])


@pytest.fixture
def cliente() -> Client:
    with override_settings(ROOT_URLCONF="config.urls_mock", MOCK_SERVICIOS_API_KEY=CLAVE):
        yield Client(HTTP_X_API_KEY=CLAVE)


def test_registro_academico_cumple_el_contrato(cliente: Client) -> None:
    datos = cliente.get("/mock/v1/registro-academico/estudiantes/DEMO-0001").json()
    esquema = propiedades("/registro-academico/estudiantes/{codigo}")
    assert set(datos) == set(esquema)
    assert set(datos["grado_bachiller"]) == set(esquema["grado_bachiller"]["properties"])
    assert set(datos["idioma"]) == set(esquema["idioma"]["properties"])
    assert datos["idioma"]["fuente"] in esquema["idioma"]["properties"]["fuente"]["enum"]
    assert cliente.get("/mock/v1/registro-academico/estudiantes/X").status_code == 404


def test_pagos_cumple_el_contrato(cliente: Client) -> None:
    respuesta = cliente.get(
        "/mock/v1/pagos/recibos/REC-DEMO-0001", {"concepto": "GRADO_BACHILLER", "dni": "90000002"}
    )
    assert set(respuesta.json()) == set(propiedades("/pagos/recibos/{numero}"))
    assert (
        cliente.get("/mock/v1/pagos/recibos/X", {"concepto": "OTRO", "dni": "1"}).status_code == 400
    )
