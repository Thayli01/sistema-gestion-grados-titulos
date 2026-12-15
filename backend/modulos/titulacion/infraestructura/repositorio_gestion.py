"""Adaptador ORM del puerto `RepositorioGestion` (solicitudes de cambio, retiros, originalidad)."""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime
from typing import Any, BinaryIO
from uuid import UUID

from django.db import transaction

from modulos.compartido.infraestructura.almacen import crear_almacen
from modulos.expedientes.aplicacion.puertos import Actor
from modulos.expedientes.infraestructura.modelos import Documento, Expediente
from modulos.identidad.dominio.permisos import AmbitoExpediente
from modulos.notificaciones.infraestructura.destinatarios import ResponsablesPorRol

from ..aplicacion.casos_uso import CuentaDocente, MiembroDatos
from ..aplicacion.gestion import (
    DocumentoGestion,
    ExpedienteGestion,
    IntegranteGestion,
    RetiroDatos,
    SolicitudDatos,
)
from ..proyecto.dominio.reglas import DocenteVerificado
from ..proyecto.infraestructura.modelos import Jurado, MiembroJurado, ProyectoTesis
from .modelos import RetiroIntegrante, SolicitudCambio
from .repositorio import RepositorioTitulacionOrm


def _solicitud(s: SolicitudCambio) -> SolicitudDatos:
    return SolicitudDatos(
        s.id,
        s.expediente_id,
        s.tipo,
        s.miembro_id,
        s.miembro.docente.usuario.get_full_name() if s.miembro else "",
        s.solicitante_id,
        s.solicitante.get_full_name(),
        s.rol_solicitante,
        s.justificacion,
        s.estado,
        s.creada_en,
        s.resolucion_id,
        s.reemplazo.usuario.get_full_name() if s.reemplazo else "",
        s.resuelta_en,
    )


def _retiro(r: RetiroIntegrante) -> RetiroDatos:
    return RetiroDatos(
        r.id,
        r.expediente_id,
        r.integrante_id,
        r.integrante.estudiante.usuario.get_full_name(),
        r.motivo,
        r.sustento_id,
        r.registrado_en,
        r.rol_activo,
        r.estado,
        r.resolucion_id,
        r.resolucion.numero if r.resolucion else "",
        r.resolucion.fecha_emision if r.resolucion else None,
    )


_SOLICITUDES = SolicitudCambio.objects.select_related(
    "miembro__docente__usuario", "solicitante", "reemplazo__usuario"
)
_RETIROS = RetiroIntegrante.objects.select_related("integrante__estudiante__usuario", "resolucion")


class RepositorioGestionOrm:
    def __init__(self) -> None:
        self._titulacion = RepositorioTitulacionOrm()

    @contextmanager
    def transaccion(self) -> Iterator[None]:
        with transaction.atomic():
            yield

    def bloquear_expediente(self, expediente_id: UUID) -> ExpedienteGestion | None:
        expediente = (
            Expediente.objects.select_for_update(of=("self",))
            .select_related("escuela")
            .filter(pk=expediente_id)
            .first()
        )
        if expediente is None:
            return None
        proyecto = ProyectoTesis.objects.filter(expediente_id=expediente_id).first()
        jurado = Jurado.objects.filter(expediente_id=expediente_id).first()
        return ExpedienteGestion(
            expediente.id,
            expediente.codigo,
            expediente.estado,
            expediente.escuela.facultad_id,
            expediente.escuela_id,
            tuple(
                IntegranteGestion(
                    i.id, i.estudiante.usuario_id, i.estudiante.usuario.get_full_name()
                )
                for i in expediente.integrantes.select_related("estudiante__usuario")
            ),
            proyecto.asesor_id if proyecto else None,
            jurado is not None,
            jurado.justificacion_contratados if jurado else "",
        )

    def ambito(self, expediente_id: UUID) -> AmbitoExpediente | None:
        return self._titulacion.ambito(expediente_id)

    def miembros_vigentes(self, expediente_id: UUID) -> list[MiembroDatos]:
        return self._titulacion.miembros_vigentes(expediente_id)

    def docente(self, usuario_id: UUID) -> CuentaDocente | None:
        return self._titulacion.docente(usuario_id)

    # --- Solicitudes de cambio ----------------------------------------------------------------

    def solicitudes(self, expediente_id: UUID) -> list[SolicitudDatos]:
        return [_solicitud(s) for s in _SOLICITUDES.filter(expediente_id=expediente_id)]

    def solicitud(self, solicitud_id: UUID, *, bloquear: bool = False) -> SolicitudDatos | None:
        consulta = _SOLICITUDES.filter(pk=solicitud_id)
        if bloquear:
            consulta = consulta.select_for_update(of=("self",))
        fila = consulta.first()
        return _solicitud(fila) if fila else None

    def crear_solicitud(
        self, expediente_id: UUID, tipo: str, miembro_id: UUID | None, actor: Actor,
        justificacion: str, ahora: datetime,
    ) -> UUID:
        return SolicitudCambio.objects.create(
            expediente_id=expediente_id, tipo=tipo, miembro_id=miembro_id,
            solicitante_id=actor.usuario_id, rol_solicitante=actor.rol,
            justificacion=justificacion, creada_en=ahora,
        ).id

    def resolver_solicitud(
        self, solicitud_id: UUID, estado: str, documento_id: UUID, decision_id: UUID,
        reemplazo_id: UUID | None, ahora: datetime,
    ) -> None:
        SolicitudCambio.objects.filter(pk=solicitud_id).update(
            estado=estado, resolucion_id=documento_id, decision_id=decision_id,
            reemplazo_id=reemplazo_id, resuelta_en=ahora,
        )

    def cambiar_asesor(self, expediente_id: UUID, nuevo: DocenteVerificado) -> None:
        ProyectoTesis.objects.filter(expediente_id=expediente_id).update(
            asesor_id=nuevo.usuario_id,
            verificacion_docente={"asesor": nuevo.constancia()},
        )

    def reemplazar_miembro(
        self, miembro_id: UUID, nuevo: DocenteVerificado, justificacion_contratados: str
    ) -> None:
        anterior = MiembroJurado.objects.select_for_update().get(pk=miembro_id)
        anterior.vigente = False
        anterior.save(update_fields=["vigente"])
        MiembroJurado.objects.create(
            jurado_id=anterior.jurado_id, docente_id=nuevo.usuario_id, cargo=anterior.cargo,
            es_asesor=anterior.es_asesor, reemplaza_a=anterior,
            verificacion_docente=nuevo.constancia(),
        )
        if justificacion_contratados:
            Jurado.objects.filter(pk=anterior.jurado_id).update(
                justificacion_contratados=justificacion_contratados
            )

    # --- Retiros ------------------------------------------------------------------------------

    def retiros(self, expediente_id: UUID) -> list[RetiroDatos]:
        return [_retiro(r) for r in _RETIROS.filter(expediente_id=expediente_id)]

    def retiro(self, retiro_id: UUID) -> RetiroDatos | None:
        fila = _RETIROS.filter(pk=retiro_id).first()
        return _retiro(fila) if fila else None

    def crear_retiro(
        self, expediente_id: UUID, integrante_id: UUID, motivo: str, sustento_id: UUID | None,
        actor: Actor, ahora: datetime,
    ) -> UUID:
        return RetiroIntegrante.objects.create(
            expediente_id=expediente_id, integrante_id=integrante_id, motivo=motivo,
            sustento_id=sustento_id, registrado_por_id=actor.usuario_id, rol_activo=actor.rol,
            registrado_en=ahora,
        ).id

    def registrar_resolucion_retiro(
        self, retiro_id: UUID, documento_id: UUID, ahora: datetime
    ) -> None:
        RetiroIntegrante.objects.filter(pk=retiro_id).update(
            estado="RESOLUCION_REGISTRADA", resolucion_id=documento_id,
            resolucion_registrada_en=ahora,
        )

    def guardar_sustento(
        self, expediente_id: UUID, contenido: BinaryIO, nombre: str, actor: Actor
    ) -> UUID:
        guardado = crear_almacen().guardar(contenido, nombre)  # valida formato y tamaño
        return Documento.objects.create(
            expediente_id=expediente_id, clase="SUSTENTO", archivo=guardado.ruta,
            nombre_archivo=nombre, tipo_contenido=guardado.tipo_contenido,
            sha256=guardado.sha256, subido_por_id=actor.usuario_id,
        ).id

    # --- Documentos y originalidad ------------------------------------------------------------

    def documento(self, documento_id: UUID) -> DocumentoGestion | None:
        d = Documento.objects.select_related("tipo_requisito").filter(pk=documento_id).first()
        if d is None:
            return None
        return DocumentoGestion(
            d.id, d.expediente_id, d.clase, d.numero, d.fecha_emision,
            d.tipo_requisito.codigo if d.tipo_requisito else "",
            not Documento.objects.filter(pk=d.pk, reemplazado_por__isnull=False).exists(),
            d.verificacion_externa,
        )

    def contenido(self, documento_id: UUID) -> tuple[bytes, str]:
        d = Documento.objects.get(pk=documento_id)
        with crear_almacen().abrir(d.archivo) as archivo:
            return archivo.read(), d.nombre_archivo

    def marcar_verificacion(self, documento_id: UUID, estado: str) -> None:
        Documento.objects.filter(pk=documento_id).update(verificacion_externa=estado)

    def guardar_originalidad(
        self, expediente_id: UUID, trabajo: str, resultado: Mapping[str, Any]
    ) -> None:
        proyecto = ProyectoTesis.objects.select_for_update().get(expediente_id=expediente_id)
        proyecto.resultado_originalidad = {
            **(proyecto.resultado_originalidad or {}), trabajo: dict(resultado)
        }
        proyecto.save(update_fields=["resultado_originalidad"])

    def responsables(self, rol: str, facultad_id: int, escuela_id: int) -> list[UUID]:
        return sorted(ResponsablesPorRol().usuarios(rol, facultad_id, escuela_id), key=str)
