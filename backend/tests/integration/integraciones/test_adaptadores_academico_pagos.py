"""Adaptadores de registro académico y pagos contra el servicio simulado (T060; research R12).

El servicio simulado se ejecuta en proceso: `httpx.WSGITransport` sobre la aplicación WSGI de
Django con la configuración de URL del contenedor `mock-servicios`.
"""

from collections.abc import Iterator
from datetime import date

import httpx
import pytest
from django.core.handlers.wsgi import WSGIHandler
from django.test import override_settings

from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.integraciones.infraestructura.academico import RegistroAcademicoHttp
from modulos.integraciones.infraestructura.cliente_http import cliente_servicios_simulados
from modulos.integraciones.infraestructura.pagos import PagosHttp

# La aplicación WSGI de Django cierra conexiones al terminar cada solicitud: acceso a la base.
pytestmark = pytest.mark.django_db
CLAVE = "clave-simulador-pruebas"


@pytest.fixture
def transporte() -> Iterator[httpx.WSGITransport]:
    with override_settings(
        ROOT_URLCONF="config.urls_mock",
        MOCK_SERVICIOS_API_KEY=CLAVE,
        MOCK_SERVICIOS_URL="http://mock-servicios:8001",
        ALLOWED_HOSTS=["mock-servicios"],
    ):
        yield httpx.WSGITransport(app=WSGIHandler())


def test_situacion_academica_del_egresado(transporte: httpx.WSGITransport) -> None:
    situacion = RegistroAcademicoHttp(cliente_servicios_simulados(transporte)).situacion(
        "DEMO-0001"
    )
    assert situacion is not None
    assert situacion.dni == "90000002" and situacion.estudios_aprobados is True
    assert situacion.idioma_acreditado is True and situacion.bachiller_obtenido is False


def test_estudiante_inexistente(transporte: httpx.WSGITransport) -> None:
    assert (
        RegistroAcademicoHttp(cliente_servicios_simulados(transporte)).situacion("NO-EXISTE")
        is None
    )


def test_recibo_valido_e_invalido(transporte: httpx.WSGITransport) -> None:
    pagos = PagosHttp(cliente_servicios_simulados(transporte))
    valido = pagos.verificar_recibo("REC-DEMO-0001", "GRADO_BACHILLER", "90000002")
    assert valido.valido is True and valido.fecha_pago == date(2026, 11, 20)
    otro_concepto = pagos.verificar_recibo("REC-DEMO-0002", "GRADO_BACHILLER", "90000002")
    assert otro_concepto.valido is False and otro_concepto.motivo_rechazo
    inexistente = pagos.verificar_recibo("NO-EXISTE", "GRADO_BACHILLER", "90000002")
    assert inexistente.valido is False and inexistente.motivo_rechazo == "El recibo no existe."
    ajeno = pagos.verificar_recibo("REC-DEMO-0001", "GRADO_BACHILLER", "90000099")
    assert ajeno.valido is False


def test_servicio_no_disponible_y_clave_incorrecta(transporte: httpx.WSGITransport) -> None:
    cliente = cliente_servicios_simulados(transporte)
    with pytest.raises(ServicioExternoNoDisponible):
        cliente.obtener_json("/registro-academico/estudiantes/DEMO-0001", {"simular_error": "503"})
    with override_settings(MOCK_SERVICIOS_API_KEY="otra"):
        sin_clave = httpx.Client(
            transport=transporte, base_url="http://mock-servicios:8001/mock/v1"
        )
        assert sin_clave.get("/registro-academico/estudiantes/DEMO-0001").status_code == 401
    with override_settings(MOCK_SERVICIOS_API_KEY=""):
        assert (
            sin_clave.get(
                "/registro-academico/estudiantes/DEMO-0001", headers={"X-Api-Key": ""}
            ).status_code
            == 401
        )


def test_el_backend_no_expone_el_simulador(client) -> None:  # type: ignore[no-untyped-def]
    assert client.get("/mock/v1/registro-academico/estudiantes/DEMO-0001").status_code == 404
