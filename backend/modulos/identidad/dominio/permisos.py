"""Mapa `rol → acciones` y evaluación de ámbito (T033; research R4; FR-004, FR-026a, FR-026b).

Dominio puro: no importa Django. Las acciones de este mapa son las **generales** de cada rol.
Qué rol puede ejecutar cada transición concreta de una etapa lo deciden las máquinas de estados
de cada subproceso (research R5), que se evalúan además de este mapa, nunca en su lugar.

El ámbito limita sobre qué expedientes actúa cada asignación:
- ADMINISTRADOR y UNIDAD_CGT: institucional;
- DECANO, MESA_PARTES, PERSONAL_ADMINISTRATIVO y COMISION_DICTAMINADORA: su facultad;
- DIRECTOR_ESCUELA: su escuela;
- ESTUDIANTE: los expedientes de los que es integrante;
- ASESOR y JURADO: solo los expedientes en los que están designados.
"""

from collections.abc import Collection
from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID

from modulos.compartido.dominio.errores import AccesoDenegado


class Rol(StrEnum):
    ESTUDIANTE = "ESTUDIANTE"
    DIRECTOR_ESCUELA = "DIRECTOR_ESCUELA"
    COMISION_DICTAMINADORA = "COMISION_DICTAMINADORA"
    DECANO = "DECANO"
    ASESOR = "ASESOR"
    JURADO = "JURADO"
    MESA_PARTES = "MESA_PARTES"
    PERSONAL_ADMINISTRATIVO = "PERSONAL_ADMINISTRATIVO"
    UNIDAD_CGT = "UNIDAD_CGT"
    ADMINISTRADOR = "ADMINISTRADOR"


class Accion(StrEnum):
    CONSULTAR_EXPEDIENTE = "CONSULTAR_EXPEDIENTE"
    # Estudiante
    CREAR_EXPEDIENTE = "CREAR_EXPEDIENTE"
    ADJUNTAR_DOCUMENTO = "ADJUNTAR_DOCUMENTO"
    ENVIAR_EXPEDIENTE = "ENVIAR_EXPEDIENTE"
    SUBSANAR_OBSERVACION = "SUBSANAR_OBSERVACION"
    # Mesa de Partes (FR-026a: exclusiva)
    REGISTRAR_RECEPCION_FISICA = "REGISTRAR_RECEPCION_FISICA"
    # Personal administrativo (FR-026a: exclusiva)
    REVISAR_DOCUMENTACION = "REVISAR_DOCUMENTACION"
    # Responsables de etapa
    REGISTRAR_OBSERVACION = "REGISTRAR_OBSERVACION"
    REGISTRAR_DECISION = "REGISTRAR_DECISION"
    TRANSITAR_ETAPA = "TRANSITAR_ETAPA"
    # Administración
    ADMINISTRAR_CATALOGOS = "ADMINISTRAR_CATALOGOS"
    ADMINISTRAR_USUARIOS = "ADMINISTRAR_USUARIOS"
    CONSULTAR_AUDITORIA = "CONSULTAR_AUDITORIA"


_RESPONSABLES_ACADEMICOS = (
    Rol.DIRECTOR_ESCUELA,
    Rol.COMISION_DICTAMINADORA,
    Rol.DECANO,
    Rol.ASESOR,
    Rol.JURADO,
    Rol.UNIDAD_CGT,
)

ACCIONES_POR_ROL: dict[Rol, frozenset[Accion]] = {
    Rol.ESTUDIANTE: frozenset({
        Accion.CONSULTAR_EXPEDIENTE, Accion.CREAR_EXPEDIENTE, Accion.ADJUNTAR_DOCUMENTO,
        Accion.ENVIAR_EXPEDIENTE, Accion.SUBSANAR_OBSERVACION,
    }),
    Rol.MESA_PARTES: frozenset({
        Accion.CONSULTAR_EXPEDIENTE, Accion.REGISTRAR_RECEPCION_FISICA,
    }),
    # REGISTRAR_DECISION (decisión del 2026-12-12, F4; research R4): registro documental de las
    # decisiones de la autoridad competente, con su documento emitido; nunca las emite. Qué tipos
    # registra y en qué estados lo indica cada procedimiento.
    Rol.PERSONAL_ADMINISTRATIVO: frozenset({
        Accion.CONSULTAR_EXPEDIENTE, Accion.REVISAR_DOCUMENTACION, Accion.REGISTRAR_OBSERVACION,
        Accion.REGISTRAR_DECISION, Accion.TRANSITAR_ETAPA,
    }),
    **{
        rol: frozenset({
            Accion.CONSULTAR_EXPEDIENTE, Accion.REGISTRAR_OBSERVACION, Accion.REGISTRAR_DECISION,
            Accion.TRANSITAR_ETAPA,
        })
        for rol in _RESPONSABLES_ACADEMICOS
    },
    Rol.ADMINISTRADOR: frozenset({
        Accion.CONSULTAR_EXPEDIENTE, Accion.ADMINISTRAR_CATALOGOS, Accion.ADMINISTRAR_USUARIOS,
        Accion.CONSULTAR_AUDITORIA,
    }),
}

ROLES_POR_FACULTAD = frozenset({
    Rol.DECANO, Rol.MESA_PARTES, Rol.PERSONAL_ADMINISTRATIVO, Rol.COMISION_DICTAMINADORA,
})
ROLES_INSTITUCIONALES = frozenset({Rol.ADMINISTRADOR, Rol.UNIDAD_CGT})


@dataclass(frozen=True)
class Asignacion:
    """Asignación de un rol a un usuario, con su ámbito (data-model, `AsignacionRol`)."""

    id: UUID
    usuario_id: UUID
    rol: Rol
    facultad_id: int | None = None
    escuela_id: int | None = None
    vigente: bool = True


@dataclass(frozen=True)
class AmbitoExpediente:
    """Lo que el permiso necesita saber de un expediente para evaluar el ámbito."""

    facultad_id: int
    escuela_id: int
    integrantes: Collection[UUID] = field(default_factory=frozenset)
    asesores: Collection[UUID] = field(default_factory=frozenset)
    jurados: Collection[UUID] = field(default_factory=frozenset)


def acciones_de(rol: Rol) -> frozenset[Accion]:
    return ACCIONES_POR_ROL.get(rol, frozenset())


def en_ambito(asignacion: Asignacion, expediente: AmbitoExpediente) -> bool:
    rol, usuario = asignacion.rol, asignacion.usuario_id
    if rol in ROLES_INSTITUCIONALES:
        return True
    if rol in ROLES_POR_FACULTAD:
        facultad = asignacion.facultad_id
        return facultad is not None and facultad == expediente.facultad_id
    if rol is Rol.DIRECTOR_ESCUELA:
        escuela = asignacion.escuela_id
        return escuela is not None and escuela == expediente.escuela_id
    if rol is Rol.ESTUDIANTE:
        return usuario in expediente.integrantes
    if rol is Rol.ASESOR:
        return usuario in expediente.asesores
    if rol is Rol.JURADO:
        return usuario in expediente.jurados
    return False


def puede(
    asignacion: Asignacion, accion: Accion, expediente: AmbitoExpediente | None = None
) -> bool:
    """La asignación debe estar vigente, su rol debe tener la acción y, si la acción es sobre un
    expediente, este debe estar en su ámbito."""
    if not asignacion.vigente or accion not in acciones_de(asignacion.rol):
        return False
    return expediente is None or en_ambito(asignacion, expediente)


def exigir(
    asignacion: Asignacion, accion: Accion, expediente: AmbitoExpediente | None = None
) -> None:
    if not puede(asignacion, accion, expediente):
        raise AccesoDenegado("El rol activo no tiene permiso para esta acción.")
