"""POST /interno/tareas/revisar-plazos: programador externo de la demostración temporal
(research R16, opción B)."""

from typing import Any

import pytest
from django.test import Client

from modulos.compartido.infraestructura.modelos import EjecucionTarea

pytestmark = pytest.mark.django_db
RUTA = "/api/v1/interno/tareas/revisar-plazos"
TOKEN = "token-de-prueba-para-tareas-internas"


@pytest.fixture
def cliente() -> Client:
    return Client(enforce_csrf_checks=True)


def test_sin_token_configurado_responde_404_y_no_ejecuta(
    cliente: Client, settings: Any
) -> None:
    settings.TAREAS_INTERNAS_TOKEN = ""
    respuesta = cliente.post(RUTA, headers={"X-Token-Tareas": ""})
    assert respuesta.status_code == 404
    assert not EjecucionTarea.objects.exists()


@pytest.mark.parametrize("recibido", [None, "", "otro-token", TOKEN + "x"])
def test_token_ausente_o_distinto_responde_404_y_no_ejecuta(
    cliente: Client, settings: Any, recibido: str | None
) -> None:
    settings.TAREAS_INTERNAS_TOKEN = TOKEN
    cabeceras = {} if recibido is None else {"X-Token-Tareas": recibido}
    respuesta = cliente.post(RUTA, headers=cabeceras)
    assert respuesta.status_code == 404
    assert not EjecucionTarea.objects.exists()


def test_con_token_ejecuta_revisar_plazos_sin_sesion_ni_csrf(
    cliente: Client, settings: Any
) -> None:
    settings.TAREAS_INTERNAS_TOKEN = TOKEN
    respuesta = cliente.post(RUTA, headers={"X-Token-Tareas": TOKEN})
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert set(cuerpo) == {"estado", "alertas_registradas", "notificaciones_creadas"}
    ejecucion = EjecucionTarea.objects.get()
    assert ejecucion.tarea == EjecucionTarea.Tarea.REVISAR_PLAZOS
    assert cuerpo["estado"] == ejecucion.estado == EjecucionTarea.Estado.EXITOSA


def test_solo_acepta_post(cliente: Client, settings: Any) -> None:
    settings.TAREAS_INTERNAS_TOKEN = TOKEN
    assert cliente.get(RUTA, headers={"X-Token-Tareas": TOKEN}).status_code == 405
