"""Serializadores de la API de expedientes (T044, T045; contracts/api-sistema.yaml).

Las entradas se validan con serializadores de DRF (un error de formato responde 400
`DATOS_INVALIDOS`). Las salidas se construyen desde los datos de la aplicación, con los nombres
de los esquemas del contrato (`ExpedienteResumen`, `ExpedienteDetalle`, `Documento`, …).
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from rest_framework import serializers

from modulos.expedientes.aplicacion.casos_uso import (
    AccionDisponible,
    DetalleExpediente,
    EventoHistorial,
    RequisitoEstado,
    vencida,
)
from modulos.expedientes.aplicacion.puertos import (
    DocumentoDatos,
    EtapaDatos,
    ExpedienteDatos,
    FilaBandeja,
    ObservacionDatos,
    RecepcionDatos,
    RegistroVisible,
    SubprocesoDatos,
)

CLASES = ["REQUISITO", "CONSTANCIA_RECEPCION", "DICTAMEN", "ACTO_ADMINISTRATIVO", "RESOLUCION",
          "ACTA"]


# --- Entradas ------------------------------------------------------------------------------------


class SubprocesoRefSerializer(serializers.Serializer):
    subproceso_id = serializers.UUIDField(required=False, allow_null=True)


class TransicionSerializer(SubprocesoRefSerializer):
    accion = serializers.CharField(max_length=60)
    comentario = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ObservacionesSerializer(SubprocesoRefSerializer):
    observaciones = serializers.ListField(
        child=serializers.CharField(allow_blank=True, max_length=4000), min_length=1
    )


class LevantarSerializer(serializers.Serializer):
    comentario = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    documento_id = serializers.UUIDField(required=False, allow_null=True)


class DecisionSerializer(SubprocesoRefSerializer):
    tipo = serializers.CharField(max_length=60)
    resultado = serializers.ChoiceField(choices=["FAVORABLE", "DESFAVORABLE"])
    documento_id = serializers.UUIDField()
    solicitud_cambio_id = serializers.UUIDField(required=False, allow_null=True)


CAMPOS_BASE_DECISION = frozenset({"tipo", "resultado", "documento_id", "subproceso_id"})


class DocumentoEntradaSerializer(SubprocesoRefSerializer):
    clase = serializers.ChoiceField(choices=CLASES)
    tipo_requisito = serializers.CharField(required=False, allow_blank=True, max_length=60)
    archivo = serializers.FileField(required=False, allow_empty_file=False)
    datos = serializers.JSONField(required=False, binary=True)  # en multipart llega como texto
    numero = serializers.CharField(required=False, allow_blank=True, max_length=60)
    fecha_emision = serializers.DateField(required=False, allow_null=True)

    def validate_datos(self, valor: Any) -> Any:
        if valor is not None and not isinstance(valor, dict):
            raise serializers.ValidationError("Debe ser un objeto.")
        return valor


class RecepcionSerializer(SubprocesoRefSerializer):
    expediente_id = serializers.UUIDField()
    numero_expediente_oficial = serializers.CharField(max_length=40)
    fecha_oficial = serializers.DateTimeField()
    constancia = serializers.FileField(allow_empty_file=False)


class BandejaSerializer(serializers.Serializer):
    procedimiento = serializers.ChoiceField(
        choices=["BACHILLER", "TITULACION_TESIS"], required=False
    )
    subproceso = serializers.CharField(required=False, max_length=60)
    estado = serializers.CharField(required=False, max_length=60)
    vencidos = serializers.BooleanField(required=False, allow_null=True, default=None)
    buscar = serializers.CharField(required=False, max_length=100)
    pagina = serializers.IntegerField(required=False, min_value=1, default=1)


# --- Salidas -------------------------------------------------------------------------------------


def _texto(valor: Any) -> str | None:
    return str(valor) if valor is not None else None


def _fecha(valor: datetime | None) -> str | None:
    return valor.isoformat() if valor is not None else None


def _integrante(expediente: ExpedienteDatos, subproceso: SubprocesoDatos | None) -> str | None:
    if subproceso is None or subproceso.integrante_id is None:
        return None
    return next(
        (i.codigo_estudiante for i in expediente.integrantes if i.id == subproceso.integrante_id),
        None,
    )


def resumen(
    expediente: ExpedienteDatos, subproceso: SubprocesoDatos | None, etapa: EtapaDatos | None,
    numero: str | None, ahora: datetime,
) -> dict[str, Any]:
    return {
        "id": str(expediente.id),
        "codigo": expediente.codigo,
        "numero_expediente_oficial": numero,
        "procedimiento": expediente.procedimiento,
        "estado": expediente.estado,
        "subproceso_actual": expediente.subproceso_actual or None,
        "subproceso_id": _texto(subproceso.id) if subproceso else None,
        "integrante": _integrante(expediente, subproceso),
        "integrantes": [i.codigo_estudiante for i in expediente.integrantes],
        "escuela": expediente.escuela,
        "etapa_actual": etapa.codigo if etapa else None,
        "vence": _fecha(etapa.vence) if etapa else None,
        "vencida": vencida(etapa, ahora),
        "creado_en": _fecha(expediente.creado_en),
        "cerrado_en": _fecha(expediente.cerrado_en),
    }


def fila(f: FilaBandeja, ahora: datetime) -> dict[str, Any]:
    return resumen(f.expediente, f.subproceso, f.etapa, f.numero_expediente_oficial, ahora)


def etapa(
    e: EtapaDatos, subprocesos: dict[UUID, SubprocesoDatos], ahora: datetime
) -> dict[str, Any]:
    subproceso = subprocesos.get(e.subproceso_id) if e.subproceso_id else None
    return {
        "id": str(e.id), "subproceso_id": _texto(e.subproceso_id), "codigo": e.codigo,
        "nombre": e.nombre, "subproceso": subproceso.tipo if subproceso else None,
        "rol_responsable": e.rol_responsable, "estado": e.estado, "inicio": _fecha(e.inicio),
        "vence": _fecha(e.vence), "vencida": vencida(e, ahora),
        "completada_en": _fecha(e.completada_en),
    }


def documento(d: DocumentoDatos) -> dict[str, Any]:
    return {
        "id": str(d.id), "clase": d.clase, "subproceso_id": _texto(d.subproceso_id),
        "tipo_requisito": d.tipo_requisito, "nombre_archivo": d.nombre_archivo or None,
        "numero": d.numero or None,
        "fecha_emision": d.fecha_emision.isoformat() if d.fecha_emision else None,
        "verificacion_externa": d.verificacion_externa or None,
        "datos": dict(d.datos) if d.datos else None,
        "subido_en": _fecha(d.subido_en), "vigente": d.vigente,
        "reemplazado_por_id": _texto(d.reemplazado_por_id),
    }


def observacion(o: ObservacionDatos) -> dict[str, Any]:
    return {
        "id": str(o.id), "etapa": o.etapa_codigo, "subproceso_id": _texto(o.subproceso_id),
        "ronda": o.ronda, "texto": o.texto, "estado": o.estado,
        "plazo_levantamiento": _fecha(o.plazo_levantamiento),
    }


def recepcion(r: RecepcionDatos) -> dict[str, Any]:
    return {
        "subproceso_id": _texto(r.subproceso_id),
        "numero_expediente_oficial": r.numero_expediente_oficial,
        "fecha_oficial": _fecha(r.fecha_oficial), "tramite": r.tramite,
        "constancia_id": str(r.constancia_id), "registrado_por": str(r.registrado_por_id),
    }


def _subproceso(
    s: SubprocesoDatos, expediente: ExpedienteDatos, etapas: dict[UUID, EtapaDatos],
    ahora: datetime,
) -> dict[str, Any]:
    actual = etapas.get(s.etapa_actual_id) if s.etapa_actual_id else None
    return {
        "id": str(s.id), "tipo": s.tipo, "estado": s.estado,
        "integrante": _integrante(expediente, s),
        "etapa_actual": actual.codigo if actual else None,
        "etapa_actual_id": _texto(s.etapa_actual_id),
        "vence": _fecha(actual.vence) if actual else None, "vencida": vencida(actual, ahora),
        "iniciado_en": _fecha(s.iniciado_en), "concluido_en": _fecha(s.concluido_en),
    }


def _requisito(r: RequisitoEstado) -> dict[str, Any]:
    return {
        "codigo": r.codigo, "descripcion": r.descripcion, "articulo": r.articulo,
        "obligatorio": r.obligatorio, "cumplido": r.cumplido, "tipo_dato": r.tipo_dato or None,
        "documento": documento(r.documento) if r.documento else None,
        "subproceso_id": _texto(r.subproceso_id),
        "validacion_pendiente": r.validacion_pendiente or None,
    }


def _accion(a: AccionDisponible) -> dict[str, Any]:
    datos = {
        "accion": a.accion, "etiqueta": a.etiqueta, "subproceso_id": _texto(a.subproceso_id),
        "tipo": a.tipo,
    }
    if a.tipo_decision:
        datos["tipo_decision"] = a.tipo_decision
    return datos


def detalle(d: DetalleExpediente) -> dict[str, Any]:
    etapas = {e.id: e for e in d.etapas}
    subprocesos = {s.id: s for s in d.subprocesos}
    unico = [s for s in d.subprocesos if s.abierto]
    datos = resumen(
        d.expediente, unico[0] if len(unico) == 1 else None, d.etapa_actual,
        d.numero_expediente_oficial, d.ahora,
    )
    datos.update({
        "subprocesos": [_subproceso(s, d.expediente, etapas, d.ahora) for s in d.subprocesos],
        "alertas_plazo": [],  # las agrega la vista (`alertas_del_expediente`, T122)
        "etapas": [etapa(e, subprocesos, d.ahora) for e in d.etapas],
        "requisitos": [_requisito(r) for r in d.requisitos],
        "observaciones_pendientes": [observacion(o) for o in d.observaciones_pendientes],
        "acciones_disponibles": [_accion(a) for a in d.acciones_disponibles],
        "recepciones": [recepcion(r) for r in d.recepciones],
        "documentos": [documento(x) for x in d.documentos],
        "avisos_normativos": d.avisos_normativos,
    })
    return datos


def evento_historial(e: EventoHistorial) -> dict[str, Any]:
    return {
        "fecha_hora": _fecha(e.fecha_hora), "evento": e.evento, "descripcion": e.descripcion,
        "rol_activo": e.rol_activo, "actor": e.actor, "etapa": e.etapa,
        "subproceso_id": e.subproceso_id, "documento_id": e.documento_id,
    }


def registro_auditoria(r: RegistroVisible) -> dict[str, Any]:
    return {
        "fecha_hora": _fecha(r.fecha_hora), "id": str(r.id), "usuario": _texto(r.usuario_id),
        "rol_activo": r.rol_activo or None, "accion": r.accion, "entidad": r.entidad,
        "entidad_id": r.entidad_id, "resumen": dict(r.resumen),
    }
