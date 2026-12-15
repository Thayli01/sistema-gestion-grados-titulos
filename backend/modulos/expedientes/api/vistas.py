"""Vistas del núcleo de expedientes (T044; contracts/api-sistema.yaml, etiqueta Expedientes).

Solo traducen HTTP a casos de uso: no contienen reglas. La clase de permiso por defecto exige
sesión y rol activo vigente y, si la vista declara `accion`, que el rol la tenga en el mapa
general; el ámbito del expediente, la máquina inscrita y la regla de cada decisión los evalúan
los casos de uso. Los códigos de error 400, 403, 404 y 409 son los del contrato.
"""

from typing import Any
from uuid import UUID

from django.http import FileResponse
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.expedientes.aplicacion.casos_uso import (
    AdjuntarDocumento,
    ArchivoNuevo,
    ConsultarAuditoria,
    ConsultarBandeja,
    ConsultarDetalle,
    ConsultarHistorial,
    DescargarDocumento,
    EjecutarTransicion,
    EnviarExpediente,
    LevantarObservacion,
    RegistrarDecision,
    RegistrarObservacion,
    ReintentarVerificacionExterna,
)
from modulos.expedientes.aplicacion.puertos import Actor, FiltroBandeja
from modulos.expedientes.infraestructura.composicion import caso
from modulos.identidad.dominio.permisos import Accion
from modulos.plazos.infraestructura.consultas import alerta_por_etapa, alertas_del_expediente

from . import serializadores as s

DESCRIPCIONES = {
    400: "ProblemaValidacion: DATOS_INVALIDOS, SUBPROCESO_REQUERIDO u otro código de la ruta.",
    403: "ACCESO_DENEGADO o ROL_ACTIVO_REQUERIDO.",
    404: "NO_ENCONTRADO: no existe o no es visible para el usuario.",
    409: "TRANSICION_NO_PERMITIDA, EXPEDIENTE_OCUPADO u otro conflicto de la ruta.",
    503: "Un servicio externo o el almacenamiento no respondió; no se guarda nada.",
}


def respuestas(exito: int, *errores: int) -> dict[int, OpenApiResponse]:
    resultado = {exito: OpenApiResponse(description="OK")}
    resultado.update({c: OpenApiResponse(description=DESCRIPCIONES[c]) for c in errores})
    return resultado


def actor(request: Request) -> Actor:
    return Actor(request.user.pk, request.asignacion_activa)  # type: ignore[attr-defined]


def detalle(request: Request, expediente_id: UUID, estado: int = status.HTTP_200_OK) -> Response:
    datos = caso(ConsultarDetalle).ejecutar(actor(request), expediente_id)
    cuerpo = s.detalle(datos)
    cuerpo["alertas_plazo"] = alertas_del_expediente(expediente_id)
    return Response(cuerpo, status=estado)


class BandejaVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(parameters=[s.BandejaSerializer], responses=respuestas(200, 400))
    def get(self, request: Request) -> Response:
        filtro = s.BandejaSerializer(data=request.query_params)
        filtro.is_valid(raise_exception=True)
        consulta = caso(ConsultarBandeja)
        total, filas = consulta.ejecutar(actor(request), FiltroBandeja(**filtro.validated_data))
        ahora = consulta.d.reloj.ahora()
        # Aditivo (T123): alerta registrada por revisar_plazos para la etapa de la fila.
        alertas = alerta_por_etapa([f.etapa.id for f in filas if f.etapa], ahora)
        resultados = [
            {**s.fila(f, ahora), "alerta_plazo": alertas.get(f.etapa.id) if f.etapa else None}
            for f in filas
        ]
        return Response({"total": total, "resultados": resultados})


class DetalleVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(responses=respuestas(200, 403, 404))
    def get(self, request: Request, id: UUID) -> Response:
        return detalle(request, id)


class EnviarVista(APIView):
    accion = Accion.ENVIAR_EXPEDIENTE

    @extend_schema(request=s.SubprocesoRefSerializer, responses=respuestas(200, 400, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        datos = s.SubprocesoRefSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        caso(EnviarExpediente).ejecutar(
            actor(request), id, datos.validated_data.get("subproceso_id")
        )
        return detalle(request, id)


class DocumentosVista(APIView):
    @extend_schema(
        request={"multipart/form-data": s.DocumentoEntradaSerializer},
        responses=respuestas(201, 400, 403, 404, 409, 503),
    )
    def post(self, request: Request, id: UUID) -> Response:
        entrada = s.DocumentoEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        v = entrada.validated_data
        archivo = v.get("archivo")
        documento = caso(AdjuntarDocumento).ejecutar(
            actor(request), id, v["clase"],
            archivo=ArchivoNuevo(archivo, archivo.name) if archivo else None,
            subproceso_id=v.get("subproceso_id"), tipo_requisito=v.get("tipo_requisito") or None,
            datos=v.get("datos"), numero=v.get("numero", ""),
            fecha_emision=v.get("fecha_emision"),
        )
        return Response(s.documento(documento), status=status.HTTP_201_CREATED)


class ArchivoVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(responses=respuestas(200, 403, 404, 503))
    def get(self, request: Request, id: UUID) -> FileResponse:
        documento, contenido = caso(DescargarDocumento).ejecutar(actor(request), id)
        return FileResponse(
            contenido, as_attachment=True, filename=documento.nombre_archivo or str(documento.id),
            content_type=documento.tipo_contenido or "application/octet-stream",
        )


class ReintentarVista(APIView):
    @extend_schema(request=None, responses=respuestas(200, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        documento = caso(ReintentarVerificacionExterna).ejecutar(actor(request), id)
        return Response(s.documento(documento))


class TransicionesVista(APIView):
    @extend_schema(request=s.TransicionSerializer, responses=respuestas(200, 400, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        datos = s.TransicionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        # El comentario no se guarda: la auditoría no registra texto libre (research R10).
        caso(EjecutarTransicion).ejecutar(
            actor(request), id, datos.validated_data["accion"],
            datos.validated_data.get("subproceso_id"),
        )
        return detalle(request, id)


class ObservacionesVista(APIView):
    accion = Accion.REGISTRAR_OBSERVACION

    @extend_schema(request=s.ObservacionesSerializer, responses=respuestas(201, 400, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        datos = s.ObservacionesSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        creadas = caso(RegistrarObservacion).ejecutar(
            actor(request), id, datos.validated_data["observaciones"],
            datos.validated_data.get("subproceso_id"),
        )
        return Response([s.observacion(o) for o in creadas], status=status.HTTP_201_CREATED)


class LevantarVista(APIView):
    accion = Accion.SUBSANAR_OBSERVACION

    @extend_schema(request=s.LevantarSerializer, responses=respuestas(200, 400, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        datos = s.LevantarSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        levantada = caso(LevantarObservacion).ejecutar(
            actor(request), id, datos.validated_data.get("comentario", ""),
            datos.validated_data.get("documento_id"),
        )
        return Response(s.observacion(levantada))


class DecisionesVista(APIView):
    accion = Accion.REGISTRAR_DECISION

    @extend_schema(request=s.DecisionSerializer, responses=respuestas(201, 400, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        datos = s.DecisionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        v = datos.validated_data
        # Campos adicionales: todo lo que no es de la decisión base y tiene valor. El caso de
        # uso solo los admite si el manejador del tipo los declara (CAMPO_NO_ADMITIDO).
        adicionales: dict[str, Any] = {
            clave: str(valor) if isinstance(valor, UUID) else valor
            for clave, valor in request.data.items()
            if clave not in s.CAMPOS_BASE_DECISION and valor not in (None, "")
        }
        if v.get("solicitud_cambio_id") is not None:
            adicionales["solicitud_cambio_id"] = str(v["solicitud_cambio_id"])
        caso(RegistrarDecision).ejecutar(
            actor(request), id, v["tipo"], v["resultado"], v["documento_id"],
            v.get("subproceso_id"), adicionales,
        )
        return detalle(request, id, status.HTTP_201_CREATED)


class HistorialVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(responses=respuestas(200, 403, 404))
    def get(self, request: Request, id: UUID) -> Response:
        eventos = caso(ConsultarHistorial).ejecutar(actor(request), id)
        return Response([s.evento_historial(e) for e in eventos])


class AuditoriaExpedienteVista(APIView):
    accion = Accion.CONSULTAR_AUDITORIA

    @extend_schema(tags=["Auditoría"], responses=respuestas(200, 403, 404))
    def get(self, request: Request, id: UUID) -> Response:
        registros = caso(ConsultarAuditoria).ejecutar(actor(request), id)
        return Response([s.registro_auditoria(r) for r in registros])
