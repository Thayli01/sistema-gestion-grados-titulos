"""Adaptador ORM del puerto `RepositorioTitulacion` (T106)."""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db import transaction

from modulos.expedientes.aplicacion.puertos import SubprocesoDatos
from modulos.expedientes.infraestructura.modelos import Documento, Expediente
from modulos.expedientes.infraestructura.repositorios import RepositorioExpedientesOrm
from modulos.identidad.dominio.permisos import AmbitoExpediente
from modulos.identidad.infraestructura.modelos import Docente, Estudiante, Usuario

from ..aplicacion.casos_uso import (
    CuentaDocente,
    FichaTesista,
    MiembroDatos,
    SustentacionDatos,
)
from ..dominio.procedimiento import CONCLUIDO, PROCEDIMIENTO
from ..proyecto.infraestructura.modelos import MiembroJurado, ProyectoTesis
from ..sustentacion.infraestructura.modelos import Calificacion, Sustentacion


def _ficha(estudiante: Estudiante) -> FichaTesista:
    return FichaTesista(
        estudiante.usuario_id,
        estudiante.codigo,
        estudiante.usuario.dni,
        estudiante.escuela_id,
        estudiante.escuela.permite_tesis_grupal,
    )


def _sustentacion(s: Sustentacion) -> SustentacionDatos:
    return SustentacionDatos(
        s.id,
        s.expediente_id,
        s.intento,
        s.fecha_hora,
        s.lugar,
        s.preside_id,
        s.publicada_en,
        s.estado,
        s.nota_final,
        s.resultado,
        s.con_observaciones,
        s.cerrada_en,
    )


class RepositorioTitulacionOrm:
    @contextmanager
    def transaccion(self) -> Iterator[None]:
        with transaction.atomic():
            yield

    def ficha(self, usuario_id: UUID) -> FichaTesista | None:
        estudiante = (
            Estudiante.objects.select_related("usuario", "escuela")
            .filter(usuario_id=usuario_id)
            .first()
        )
        return _ficha(estudiante) if estudiante else None

    def ficha_por_codigo(self, codigo: str) -> FichaTesista | None:
        estudiante = (
            Estudiante.objects.select_related("usuario", "escuela").filter(codigo=codigo).first()
        )
        return _ficha(estudiante) if estudiante else None

    def bloquear_cuenta(self, usuario_id: UUID) -> None:
        # Serializa dos registros simultáneos del mismo estudiante.
        list(Usuario.objects.select_for_update().filter(pk=usuario_id).values_list("pk"))

    def titulacion_en_curso(self, usuario_id: UUID) -> bool:
        return (
            Expediente.objects.filter(
                procedimiento=PROCEDIMIENTO, integrantes__estudiante__usuario_id=usuario_id
            )
            .exclude(estado=CONCLUIDO)
            .exists()
        )

    def docente(self, usuario_id: UUID) -> CuentaDocente | None:
        docente = Docente.objects.select_related("usuario").filter(usuario_id=usuario_id).first()
        if docente is None:
            return None
        return CuentaDocente(
            docente.usuario_id, docente.usuario.dni, docente.usuario.get_full_name()
        )

    def guardar_proyecto(self, expediente_id: UUID, datos: Mapping[str, Any]) -> None:
        ProyectoTesis.objects.create(expediente_id=expediente_id, **datos)

    def ambito(self, expediente_id: UUID) -> AmbitoExpediente | None:
        expediente = Expediente.objects.select_related("escuela").filter(pk=expediente_id).first()
        if expediente is None:
            return None
        integrantes = frozenset(
            expediente.integrantes.values_list("estudiante__usuario_id", flat=True)
        )
        asesores = frozenset(
            ProyectoTesis.objects.filter(expediente_id=expediente_id).values_list(
                "asesor_id", flat=True
            )
        )
        jurados = frozenset(
            MiembroJurado.objects.filter(
                jurado__expediente_id=expediente_id, vigente=True
            ).values_list("docente_id", flat=True)
        )
        return AmbitoExpediente(
            expediente.escuela.facultad_id, expediente.escuela_id, integrantes, asesores, jurados
        )

    def subprocesos(self, expediente_id: UUID) -> list[SubprocesoDatos]:
        return RepositorioExpedientesOrm().subprocesos(expediente_id)

    def miembros_vigentes(self, expediente_id: UUID) -> list[MiembroDatos]:
        return [
            MiembroDatos(
                m.id,
                m.docente_id,
                m.docente.usuario.get_full_name(),
                m.cargo,
                m.es_asesor,
                m.verificacion_docente,
            )
            for m in MiembroJurado.objects.select_related("docente__usuario")
            .filter(jurado__expediente_id=expediente_id, vigente=True)
            .order_by("-cargo", "docente__usuario__apellido_paterno")
        ]

    def sustentaciones(self, expediente_id: UUID) -> list[SustentacionDatos]:
        return [
            _sustentacion(s)
            for s in Sustentacion.objects.filter(expediente_id=expediente_id).order_by("intento")
        ]

    def sustentacion(
        self, sustentacion_id: UUID, *, bloquear: bool = False
    ) -> SustentacionDatos | None:
        consulta = Sustentacion.objects.filter(pk=sustentacion_id)
        if bloquear:
            consulta = consulta.select_for_update()
        fila = consulta.first()
        return _sustentacion(fila) if fila else None

    def crear_sustentacion(
        self,
        expediente_id: UUID,
        intento: int,
        fecha_hora: datetime,
        lugar: str,
        preside_id: UUID,
        ahora: datetime,
    ) -> UUID:
        return Sustentacion.objects.create(
            expediente_id=expediente_id,
            intento=intento,
            fecha_hora=fecha_hora,
            lugar=lugar,
            preside_id=preside_id,
            estado="PROGRAMADA",
            programada_en=ahora,
        ).id

    def actualizar_sustentacion(self, sustentacion_id: UUID, **campos: Any) -> None:
        Sustentacion.objects.filter(pk=sustentacion_id).update(**campos)

    def guardar_calificacion(
        self, sustentacion_id: UUID, miembro_id: UUID, nota: int, en: datetime
    ) -> None:
        Calificacion.objects.update_or_create(
            sustentacion_id=sustentacion_id,
            miembro_id=miembro_id,
            defaults={"nota": nota, "registrada_en": en},
        )

    def calificaciones(self, sustentacion_id: UUID) -> dict[UUID, int]:
        return dict(
            Calificacion.objects.filter(sustentacion_id=sustentacion_id).values_list(
                "miembro_id", "nota"
            )
        )

    def url_repositorio(self, expediente_id: UUID) -> str:
        proyecto = ProyectoTesis.objects.filter(expediente_id=expediente_id).first()
        return proyecto.url_repositorio if proyecto else ""

    def requisitos_presentados(self, subproceso_id: UUID) -> frozenset[str]:
        return frozenset(
            Documento.objects.filter(
                subproceso_id=subproceso_id, clase="REQUISITO", reemplazado_por__isnull=True
            ).values_list("tipo_requisito__codigo", flat=True)
        )
