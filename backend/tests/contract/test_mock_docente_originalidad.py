"""Contrato de `mock_servicios` para personal docente y originalidad (T096): las respuestas tienen
exactamente las propiedades de contracts/mock-servicios.yaml y respetan sus enumeraciones."""

import io

from django.test import Client

from .test_mock_academico_pagos import cliente, contrato, propiedades  # noqa: F401 - fixture


def test_personal_docente_cumple_el_contrato(cliente: Client) -> None:  # noqa: F811
    esquema = propiedades("/personal/docentes/{dni}")
    for dni in ("90000006", "90000023"):
        datos = cliente.get(f"/mock/v1/personal/docentes/{dni}").json()
        assert set(datos) == set(esquema)
        assert datos["condicion"] in esquema["condicion"]["enum"]
    contratado = cliente.get("/mock/v1/personal/docentes/90000023").json()
    assert contratado["contrato_ininterrumpido_desde"] is not None
    assert cliente.get("/mock/v1/personal/docentes/00000000").status_code == 404


def test_originalidad_cumple_el_contrato(cliente: Client) -> None:  # noqa: F811
    operacion = contrato()["paths"]["/originalidad/analisis"]["post"]
    entrada = operacion["requestBody"]["content"]["multipart/form-data"]["schema"]
    salida = operacion["responses"]["200"]["content"]["application/json"]["schema"]["properties"]
    archivo = io.BytesIO(b"%PDF-1.4\n% tesis ficticia\n")
    archivo.name = "tesis.pdf"
    for trabajo in entrada["properties"]["tipo_trabajo"]["enum"]:
        archivo.seek(0)
        respuesta = cliente.post(
            "/mock/v1/originalidad/analisis", {"archivo": archivo, "tipo_trabajo": trabajo}
        )
        assert respuesta.status_code == 200
        datos = respuesta.json()
        assert set(datos) == set(salida)
        assert 0 <= datos["porcentaje_similitud"] <= 100
        assert datos["constancia_url"].startswith("https://")
    # El mismo contenido da el mismo resultado (datos ficticios reproducibles).
    archivo.seek(0)
    otra = cliente.post("/mock/v1/originalidad/analisis",
                        {"archivo": archivo, "tipo_trabajo": "TESIS"}).json()
    assert otra["analisis_id"] == datos["analisis_id"]
    sin_archivo = cliente.post("/mock/v1/originalidad/analisis", {"tipo_trabajo": "TESIS"})
    assert sin_archivo.status_code == 400
    assert cliente.get("/mock/v1/originalidad/analisis").status_code == 405
    assert Client().post("/mock/v1/originalidad/analisis").status_code == 401  # sin clave
