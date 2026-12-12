"""Manejador de excepciones de DRF (T028; contracts/api-sistema.yaml, Problema)."""

import pytest
from django.http import Http404
from rest_framework import exceptions, serializers
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    ExpedienteOcupado,
    NoAutenticado,
    ReglaNegocioViolada,
    RequisitoFaltante,
    ServicioExternoNoDisponible,
    TransicionNoPermitida,
)


def responder(error: Exception):
    class Vista(APIView):
        authentication_classes: list = []
        permission_classes: list = []

        def get(self, request):
            raise error

    return Vista.as_view()(APIRequestFactory().get("/api/v1/prueba"))


@pytest.mark.parametrize(
    ("error", "estado", "codigo"),
    [
        (TransicionNoPermitida("No permitida."), 409, "TRANSICION_NO_PERMITIDA"),
        (TransicionNoPermitida("Tercera ronda.", codigo="MAXIMO_RONDAS_OBSERVACION"), 409,
         "MAXIMO_RONDAS_OBSERVACION"),
        (ExpedienteOcupado("Ocupado."), 409, "EXPEDIENTE_OCUPADO"),
        (AccesoDenegado("Sin permiso."), 403, "ACCESO_DENEGADO"),
        (NoAutenticado("Incorrecto.", codigo="CREDENCIALES_INVALIDAS"), 401,
         "CREDENCIALES_INVALIDAS"),
        (ServicioExternoNoDisponible("No disponible."), 503, "SERVICIO_EXTERNO_NO_DISPONIBLE"),
    ],
)
def test_errores_de_dominio_en_formato_problema(error, estado: int, codigo: str) -> None:
    respuesta = responder(error)
    assert respuesta.status_code == estado
    assert respuesta.data == {"codigo": codigo, "mensaje": error.mensaje}


@pytest.mark.parametrize(
    ("error", "codigo"),
    [
        (ReglaNegocioViolada("Falta el subproceso.", codigo="SUBPROCESO_REQUERIDO",
                             campos={"subproceso_id": ["Es obligatorio."]}),
         "SUBPROCESO_REQUERIDO"),
        (RequisitoFaltante("Falta el recibo."), "REQUISITO_FALTANTE"),
    ],
)
def test_errores_de_validacion_en_formato_problema_validacion(error, codigo: str) -> None:
    respuesta = responder(error)
    assert respuesta.status_code == 400
    assert respuesta.data["codigo"] == codigo
    assert respuesta.data["mensaje"] == error.mensaje
    assert respuesta.data["campos"] == error.campos


def test_validacion_de_drf_con_campos() -> None:
    class Datos(serializers.Serializer):
        dni = serializers.RegexField(r"^[0-9]{8}$")

    datos = Datos(data={"dni": "123"})
    datos.is_valid()
    respuesta = responder(exceptions.ValidationError(datos.errors))
    assert respuesta.status_code == 400
    assert respuesta.data["codigo"] == "DATOS_INVALIDOS"
    assert list(respuesta.data["campos"]) == ["dni"]
    assert all(isinstance(m, str) for m in respuesta.data["campos"]["dni"])


@pytest.mark.parametrize(
    ("error", "estado", "codigo"),
    [
        (exceptions.NotAuthenticated(), 401, "NO_AUTENTICADO"),
        (exceptions.AuthenticationFailed(), 401, "NO_AUTENTICADO"),
        (exceptions.PermissionDenied(), 403, "ACCESO_DENEGADO"),
        (Http404(), 404, "NO_ENCONTRADO"),
    ],
)
def test_errores_de_drf_y_django(error, estado: int, codigo: str) -> None:
    respuesta = responder(error)
    assert respuesta.status_code == estado
    assert respuesta.data["codigo"] == codigo
    assert set(respuesta.data) == {"codigo", "mensaje"}


def test_error_no_previsto_no_se_traduce() -> None:
    with pytest.raises(ZeroDivisionError):
        responder(ZeroDivisionError())
