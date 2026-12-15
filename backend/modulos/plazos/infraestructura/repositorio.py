"""Adaptador ORM de `RevisarPlazos` (T118). Solo lee etapas e inserta alertas y notificaciones."""

from collections.abc import Iterator
from contextlib import AbstractContextManager
from datetime import datetime
from uuid import UUID

from django.db import IntegrityError, transaction

from modulos.compartido.infraestructura.modelos import EjecucionTarea
from modulos.expedientes.aplicacion.registro import REGISTRO
from modulos.expedientes.dominio.etapa import CERRADAS
from modulos.expedientes.infraestructura.modelos import Etapa, IntegranteExpediente
from modulos.identidad.dominio.permisos import Rol
from modulos.notificaciones.infraestructura.destinatarios import ResponsablesPorRol
from modulos.notificaciones.infraestructura.modelos import Notificacion

from ..aplicacion.revisar_plazos import EtapaConPlazo
from .modelos import AlertaPlazo

ROLES_DESIGNADOS = frozenset({Rol.ASESOR.value, Rol.JURADO.value})


class RepositorioPlazosOrm:
    def __init__(self, ejecucion: EjecucionTarea) -> None:
        self.ejecucion = ejecucion
        self.responsables = ResponsablesPorRol()

    def etapas_con_plazo(self) -> Iterator[EtapaConPlazo]:
        consulta = (
            Etapa.objects.filter(vence__isnull=False)
            .exclude(estado__in=[e.value for e in CERRADAS])
            .select_related("expediente")
            .order_by("vence")
        )
        for e in consulta.iterator():
            yield EtapaConPlazo(
                id=e.id, expediente_id=e.expediente_id, codigo_expediente=e.expediente.codigo,
                nombre=e.nombre, rol_responsable=e.rol_responsable, vence=e.vence,
                cerrada=False,
            )

    def transaccion(self) -> AbstractContextManager[object]:
        return transaction.atomic()

    def registrar_alerta(
        self, etapa: EtapaConPlazo, tipo: str, detectada_en: datetime
    ) -> UUID | None:
        try:
            with transaction.atomic():
                alerta = AlertaPlazo.objects.create(
                    etapa_id=etapa.id, tipo=tipo, vence=etapa.vence, detectada_en=detectada_en,
                    ejecucion=self.ejecucion,
                )
        except IntegrityError:
            return None
        return alerta.id

    def destinatarios(self, etapa: EtapaConPlazo) -> list[UUID]:
        fila = Etapa.objects.select_related(
            "expediente__escuela", "subproceso__integrante__estudiante"
        ).get(pk=etapa.id)
        expediente = fila.expediente
        facultad_id, escuela_id = expediente.escuela.facultad_id, expediente.escuela_id
        if fila.subproceso is not None and fila.subproceso.integrante is not None:
            estudiantes = [fila.subproceso.integrante.estudiante.usuario_id]
        else:
            estudiantes = list(
                IntegranteExpediente.objects.filter(expediente=expediente)
                .order_by("orden").values_list("estudiante__usuario_id", flat=True)
            )
        responsables: list[UUID] = []
        if fila.responsable_id is not None:
            responsables = [fila.responsable_id]
        elif etapa.rol_responsable in ROLES_DESIGNADOS:
            responsables = sorted(
                REGISTRO.participantes(expediente.procedimiento).participantes(
                    expediente.id, etapa.rol_responsable
                ), key=str,
            )
        elif etapa.rol_responsable != Rol.ESTUDIANTE.value:
            responsables = sorted(
                self.responsables.usuarios(etapa.rol_responsable, facultad_id, escuela_id),
                key=str,
            )
        decano: list[UUID] = []
        if etapa.rol_responsable == Rol.JURADO.value:  # Art. 27: también al Decano
            decano = sorted(
                self.responsables.usuarios(Rol.DECANO.value, facultad_id, None), key=str
            )
        return [*responsables, *estudiantes, *decano]

    def notificar(
        self, destinatario: UUID, alerta_id: UUID, tipo: str, mensaje: str, etapa: EtapaConPlazo
    ) -> bool:
        try:
            with transaction.atomic():
                Notificacion.objects.create(
                    destinatario_id=destinatario, alerta_id=alerta_id, tipo=tipo,
                    mensaje=mensaje[:500], expediente_id=etapa.expediente_id, etapa_id=etapa.id,
                )
        except IntegrityError:
            return False
        return True
