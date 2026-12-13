"""Manejador de excepciones de DRF (T028).

Traduce los errores de dominio y los de DRF a los formatos de contracts/api-sistema.yaml:
`Problema` {codigo, mensaje} para 401, 403, 404, 409 y 503, y `ProblemaValidacion`
{codigo, mensaje, campos} para 400. Nunca devuelve trazas ni detalles internos.
"""

from typing import Any

from django.core.exceptions import PermissionDenied as PermisoDjango
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as manejador_drf

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    ErrorDominio,
    ExpedienteOcupado,
    NoAutenticado,
    NoEncontrado,
    ReglaNegocioViolada,
    RequisitoFaltante,
    ServicioExternoNoDisponible,
    TransicionNoPermitida,
)

ESTADO_POR_ERROR: list[tuple[type[ErrorDominio], int]] = [
    (ReglaNegocioViolada, status.HTTP_400_BAD_REQUEST),
    (RequisitoFaltante, status.HTTP_400_BAD_REQUEST),
    (NoAutenticado, status.HTTP_401_UNAUTHORIZED),
    (AccesoDenegado, status.HTTP_403_FORBIDDEN),
    (NoEncontrado, status.HTTP_404_NOT_FOUND),
    (Conflicto, status.HTTP_409_CONFLICT),
    (TransicionNoPermitida, status.HTTP_409_CONFLICT),
    (ExpedienteOcupado, status.HTTP_409_CONFLICT),
    (ServicioExternoNoDisponible, status.HTTP_503_SERVICE_UNAVAILABLE),
]

MENSAJES = {
    status.HTTP_400_BAD_REQUEST: ("DATOS_INVALIDOS", "Revise los datos indicados."),
    status.HTTP_401_UNAUTHORIZED: ("NO_AUTENTICADO", "Inicie sesión para continuar."),
    status.HTTP_403_FORBIDDEN: ("ACCESO_DENEGADO", "No tiene permiso para esta acción."),
    status.HTTP_404_NOT_FOUND: ("NO_ENCONTRADO", "El recurso solicitado no existe."),
    status.HTTP_405_METHOD_NOT_ALLOWED: ("METODO_NO_PERMITIDO", "Operación no permitida."),
}


def _problema(codigo: str, mensaje: str, estado: int, campos: Any = None) -> Response:
    cuerpo: dict[str, Any] = {"codigo": codigo, "mensaje": mensaje}
    if estado == status.HTTP_400_BAD_REQUEST:
        cuerpo["campos"] = campos or {}
    return Response(cuerpo, status=estado)


def _campos(detalle: Any) -> dict[str, list[str]]:
    if isinstance(detalle, dict):
        return {
            str(clave): [str(m) for m in (valor if isinstance(valor, list) else [valor])]
            for clave, valor in detalle.items()
        }
    mensajes = detalle if isinstance(detalle, list) else [detalle]
    return {"no_field_errors": [str(m) for m in mensajes]}


def manejar_excepcion(error: Exception, contexto: dict[str, Any]) -> Response | None:
    if isinstance(error, ErrorDominio):
        estado = next(
            (codigo for clase, codigo in ESTADO_POR_ERROR if isinstance(error, clase)),
            status.HTTP_400_BAD_REQUEST,
        )
        return _problema(error.codigo, error.mensaje, estado, error.campos)

    if isinstance(error, Http404):
        error = exceptions.NotFound()
    elif isinstance(error, PermisoDjango):
        error = exceptions.PermissionDenied()

    respuesta = manejador_drf(error, contexto)
    if respuesta is None:
        return None  # error no previsto: Django responde 500 sin detalles (DEBUG=False)

    estado = respuesta.status_code
    codigo, mensaje = MENSAJES.get(estado, ("ERROR", "No se pudo completar la solicitud."))
    if isinstance(error, exceptions.ValidationError):
        resultado = _problema(codigo, mensaje, estado, _campos(error.detail))
    else:
        if isinstance(error, exceptions.NotAuthenticated | exceptions.AuthenticationFailed):
            # Con autenticación por sesión, DRF convierte "sin sesión" en 403 porque el esquema
            # no tiene cabecera WWW-Authenticate. El contrato exige 401 (NoAutenticado).
            estado = status.HTTP_401_UNAUTHORIZED
            codigo, mensaje = MENSAJES[estado]
        resultado = _problema(codigo, mensaje, estado)
    for cabecera in ("WWW-Authenticate", "Retry-After", "Allow"):
        if cabecera in respuesta:
            resultado[cabecera] = respuesta[cabecera]
    return resultado
