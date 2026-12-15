"""Cliente HTTP base de las integraciones (T021; research R12)."""

import httpx
import pytest

from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.integraciones.infraestructura.cliente_http import MENSAJE, ClienteHttp


def cliente(manejador, cabeceras=None) -> ClienteHttp:  # type: ignore[no-untyped-def]
    return ClienteHttp("http://externo.test/api", cabeceras, 1.0, httpx.MockTransport(manejador))


def test_devuelve_el_json_y_envia_los_parametros_y_la_cabecera() -> None:
    vistas: list[httpx.Request] = []

    def manejador(solicitud: httpx.Request) -> httpx.Response:
        vistas.append(solicitud)
        return httpx.Response(200, json={"ok": True})

    datos = cliente(manejador, {"X-Api-Key": "k"}).obtener_json("/recurso/1", {"a": "b"})
    assert datos == {"ok": True}
    assert vistas[0].url.path == "/api/recurso/1" and vistas[0].url.params["a"] == "b"
    assert vistas[0].headers["X-Api-Key"] == "k"


def test_404_es_none() -> None:
    assert cliente(lambda s: httpx.Response(404)).obtener_json("/x") is None


@pytest.mark.parametrize(
    "manejador",
    [
        lambda s: httpx.Response(503),
        lambda s: httpx.Response(500, json={"detalle": "traza interna"}),
        lambda s: httpx.Response(401),
        lambda s: httpx.Response(200, content=b"no es json"),
    ],
)
def test_errores_del_servicio_son_servicio_no_disponible(manejador) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ServicioExternoNoDisponible) as error:
        cliente(manejador).obtener_json("/x")
    assert error.value.mensaje == MENSAJE


@pytest.mark.parametrize(
    "excepcion", [httpx.ConnectError("rechazada"), httpx.ReadTimeout("tiempo agotado")]
)
def test_fallos_de_red_no_revelan_detalles(excepcion: Exception) -> None:
    def manejador(solicitud: httpx.Request) -> httpx.Response:
        raise excepcion

    with pytest.raises(ServicioExternoNoDisponible) as error:
        cliente(manejador).obtener_json("/x")
    assert "rechazada" not in error.value.mensaje and "tiempo" not in error.value.mensaje
