"""Adaptadores de personal docente y originalidad (T094; research R12).

Contra el servicio simulado en proceso (`httpx.WSGITransport` sobre la configuración de URL del
contenedor `mock-servicios`) y con transportes de prueba para los errores de red. Incluye el caso
de extremo a extremo: con el servicio de originalidad caído, `POST /titulacion/{id}/originalidad`
deja el documento NO_DISPONIBLE y el reintento genérico lo completa cuando el servicio responde.
"""

from collections.abc import Iterator
from datetime import date

import httpx
import pytest
from django.core.handlers.wsgi import WSGIHandler
from django.test import override_settings

from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.identidad.infraestructura.modelos import Rol, Usuario
from modulos.integraciones.infraestructura.cliente_http import (
    ClienteHttp,
    cliente_servicios_simulados,
)
from modulos.integraciones.infraestructura.docentes import PersonalDocenteHttp, anios_cumplidos
from modulos.integraciones.infraestructura.originalidad import OriginalidadHttp
from tests.integration.titulacion.test_gestion_titulacion import (  # noqa: F401 - fixtures
    Expedi,
    OriginalidadFalsa,
    entorno,
    p,
    q,
)
from tests.integration.titulacion.test_recorrido_titulacion import cliente

pytestmark = pytest.mark.django_db
CLAVE = "clave-simulador-pruebas"
PDF = b"%PDF-1.4\n% tesis ficticia\n"


@pytest.fixture
def transporte() -> Iterator[httpx.WSGITransport]:
    with override_settings(
        ROOT_URLCONF="config.urls_mock",
        MOCK_SERVICIOS_API_KEY=CLAVE,
        MOCK_SERVICIOS_URL="http://mock-servicios:8001",
        ALLOWED_HOSTS=["mock-servicios"],
    ):
        yield httpx.WSGITransport(app=WSGIHandler())


def falso(respuesta: httpx.Response | Exception) -> ClienteHttp:
    def manejar(solicitud: httpx.Request) -> httpx.Response:
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta

    return ClienteHttp(
        "http://mock-servicios:8001/mock/v1", transporte=httpx.MockTransport(manejar)
    )


# --- Personal docente ---------------------------------------------------------------------------


def test_docente_nombrado_y_contratado(transporte: httpx.WSGITransport) -> None:
    simulado = cliente_servicios_simulados(transporte)
    personal = PersonalDocenteHttp(simulado, lambda: date(2026, 12, 14))
    nombrado = personal.situacion("90000006")
    assert nombrado is not None
    assert (nombrado.condicion, nombrado.categoria, nombrado.antiguedad_anios) == (
        "NOMBRADO", "ASOCIADO", 12
    )
    assert nombrado.activo is True
    contratado = personal.situacion("90000023")
    assert contratado is not None and contratado.condicion == "CONTRATADO"
    # La antigüedad del contratado se cuenta desde su contrata ininterrumpida (Art. 20, 32).
    assert contratado.antiguedad_anios == 1
    mas_tarde = PersonalDocenteHttp(simulado, lambda: date(2027, 8, 1))
    assert mas_tarde.situacion("90000023").antiguedad_anios == 2  # type: ignore[union-attr]


def test_docente_inexistente(transporte: httpx.WSGITransport) -> None:
    personal = PersonalDocenteHttp(cliente_servicios_simulados(transporte))
    assert personal.situacion("00000000") is None


@pytest.mark.parametrize(
    "respuesta",
    [
        httpx.Response(500),
        httpx.Response(503),
        httpx.Response(200, text="no es json"),
        httpx.Response(200, json={"dni": "1"}),  # faltan campos del contrato
        httpx.ConnectError("rechazada"),
        httpx.ReadTimeout("tiempo agotado"),
    ],
)
def test_docente_error_o_no_disponible(respuesta: httpx.Response | Exception) -> None:
    with pytest.raises(ServicioExternoNoDisponible):
        PersonalDocenteHttp(falso(respuesta)).situacion("90000006")


def test_anios_cumplidos() -> None:
    assert anios_cumplidos(date(2025, 8, 1), date(2027, 7, 31)) == 1
    assert anios_cumplidos(date(2025, 8, 1), date(2027, 8, 1)) == 2
    assert anios_cumplidos(date(2030, 1, 1), date(2026, 1, 1)) == 0


# --- Originalidad -------------------------------------------------------------------------------


def test_originalidad_responde_porcentaje_y_constancia(transporte: httpx.WSGITransport) -> None:
    servicio = OriginalidadHttp(cliente_servicios_simulados(transporte))
    analisis = servicio.analizar(PDF, "tesis.pdf", "TESIS")
    assert 0 <= analisis.porcentaje_similitud <= 100
    assert analisis.analisis_id.startswith("ORI-")
    assert analisis.constancia_url.endswith(analisis.analisis_id)
    assert servicio.analizar(PDF, "otra.pdf", "PROYECTO_TESIS") == analisis  # mismo contenido


@pytest.mark.parametrize(
    "respuesta",
    [
        httpx.Response(503),
        httpx.Response(400, json={"codigo": "DATOS_INVALIDOS"}),
        httpx.Response(200, json={"analisis_id": "x"}),
        httpx.ConnectError("rechazada"),
        httpx.ReadTimeout("tiempo agotado"),
    ],
)
def test_originalidad_error_o_no_disponible(respuesta: httpx.Response | Exception) -> None:
    with pytest.raises(ServicioExternoNoDisponible):
        OriginalidadHttp(falso(respuesta)).analizar(PDF, "tesis.pdf", "TESIS")


def test_originalidad_caida_queda_pendiente_y_el_reintento_la_completa(
    q: dict[str, Usuario],  # noqa: F811
) -> None:
    e = Expedi(q)
    asesor = cliente(q["asesor"], Rol.ASESOR)
    documento = next(r["documento"]["id"] for r in e.t1.get(e.base).json()["requisitos"]
                     if r["codigo"] == "PROY_DOCUMENTO")
    OriginalidadFalsa.caido = True
    pendiente = asesor.post(f"{e.tit}/originalidad",
                            {"trabajo": "PROYECTO_TESIS", "documento_id": documento},
                            format="json")
    assert pendiente.status_code == 201
    assert pendiente.json()["verificacion_externa"] == "NO_DISPONIBLE"
    sigue = e.t1.post(f"/api/v1/documentos/{documento}/reintentar-verificacion")
    assert sigue.json()["verificacion_externa"] == "NO_DISPONIBLE"  # el servicio sigue caído
    OriginalidadFalsa.caido = False
    listo = e.t1.post(f"/api/v1/documentos/{documento}/reintentar-verificacion")
    assert listo.json()["verificacion_externa"] == "VERIFICADO"
    assert "PROYECTO_TESIS" in e.t1.get(f"{e.tit}/proyecto").json()["originalidad"]
