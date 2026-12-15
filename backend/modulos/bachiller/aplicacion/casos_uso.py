"""Casos de uso del grado de bachiller (T068; FR-005, FR-006, FR-009; Art. 10).

`CrearSolicitudBachiller`: el estudiante crea su solicitud en BORRADOR. Antes, se consulta su
situación en el registro académico (servicio simulado) para completar sus datos y comprobar que
la ficha coincide; no hay otra solicitud de bachiller en curso (409, contrato). El expediente se
crea con el caso de uso genérico del núcleo (código del generador y parámetros congelados).
El envío (BORRADOR → PENDIENTE_RECEPCION_FISICA, con requisitos completos) es el genérico
`EnviarExpediente` del núcleo; no se duplica aquí.
"""

from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    ReglaNegocioViolada,
)
from modulos.expedientes.aplicacion.puertos import Actor, ExpedienteDatos
from modulos.identidad.dominio.permisos import Accion, Rol, puede
from modulos.integraciones.aplicacion.puertos import RegistroAcademico, SituacionAcademica

from ..dominio.procedimiento import PROCEDIMIENTO


@dataclass(frozen=True)
class FichaEstudiante:
    usuario_id: UUID
    codigo: str
    dni: str
    escuela_id: int
    escuela_codigo: str


class EstudiantesBachiller(Protocol):
    def ficha_bloqueada(self, usuario_id: UUID) -> FichaEstudiante | None:
        """La ficha del estudiante, bloqueada hasta el fin de la transacción."""
        ...

    def solicitud_en_curso(self, usuario_id: UUID) -> bool: ...

    def actualizar_datos_academicos(
        self, usuario_id: UUID, situacion: SituacionAcademica
    ) -> None: ...


class Transaccion(Protocol):
    def transaccion(self) -> AbstractContextManager[None]: ...


CrearExpediente = Callable[[Actor, str, int, Sequence[UUID]], ExpedienteDatos]


class CrearSolicitudBachiller:
    def __init__(
        self,
        estudiantes: EstudiantesBachiller,
        registro_academico: RegistroAcademico,
        unidad_trabajo: Transaccion,
        crear_expediente: CrearExpediente,
    ) -> None:
        self.estudiantes = estudiantes
        self.registro_academico = registro_academico
        self.unidad_trabajo = unidad_trabajo
        self.crear_expediente = crear_expediente

    def ejecutar(self, actor: Actor) -> ExpedienteDatos:
        if actor.rol != Rol.ESTUDIANTE.value or not puede(
            actor.asignacion, Accion.CREAR_EXPEDIENTE
        ):
            raise AccesoDenegado("Solo un estudiante puede registrar su solicitud de bachiller.")
        with self.unidad_trabajo.transaccion():
            ficha = self.estudiantes.ficha_bloqueada(actor.usuario_id)
            if ficha is None:
                raise ReglaNegocioViolada(
                    "Su cuenta no tiene ficha de estudiante. Comuníquese con el administrador.",
                    codigo="FICHA_ESTUDIANTE_REQUERIDA",
                )
            if self.estudiantes.solicitud_en_curso(actor.usuario_id):
                raise Conflicto(
                    "Ya tiene una solicitud de bachiller en curso.", codigo="SOLICITUD_EN_CURSO"
                )
            situacion = self.registro_academico.situacion(ficha.codigo)
            if situacion is None:
                raise ReglaNegocioViolada(
                    "Su código de estudiante no figura en el registro académico.",
                    codigo="ESTUDIANTE_NO_REGISTRADO",
                )
            if situacion.dni != ficha.dni or situacion.escuela_codigo != ficha.escuela_codigo:
                raise ReglaNegocioViolada(
                    "Los datos del registro académico no coinciden con su ficha (DNI o escuela). "
                    "Comuníquese con el administrador.",
                    codigo="DATOS_ACADEMICOS_DISCREPANTES",
                )
            self.estudiantes.actualizar_datos_academicos(actor.usuario_id, situacion)
            return self.crear_expediente(actor, PROCEDIMIENTO, ficha.escuela_id, [actor.usuario_id])
