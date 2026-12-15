"""Registro de extensiones del núcleo de expedientes (T042; research R2, "Extensión del núcleo
por procedimiento" y "Vocabulario extensible").

Cada procedimiento inscribe aquí, desde el `ready()` de su aplicación, su
`DefinicionProcedimiento`, sus manejadores de decisión, sus verificadores de requisitos y su
adaptador de `ParticipantesExpediente`. `expedientes` nunca importa al módulo que se inscribe.

Comportamiento:
- una segunda inscripción para el mismo procedimiento, tipo de decisión (del mismo
  procedimiento) o código de requisito falla al arrancar (`InscripcionDuplicada`); dos efectos
  para la misma transición fallan al construir la definición;
- un mismo valor de vocabulario inscrito por dos procedimientos no es un duplicado;
- un valor que no es genérico del núcleo ni lo inscribió el procedimiento del expediente:
  400 `TIPO_NO_REGISTRADO`;
- sin definición: 409 `PROCEDIMIENTO_NO_REGISTRADO`; sin verificador: 409
  `VERIFICADOR_NO_REGISTRADO`.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from modulos.compartido.dominio.errores import Conflicto, ReglaNegocioViolada
from modulos.expedientes.dominio.maquina_estados import MaquinaEstados

from .puertos import (
    GENERICOS,
    MAQUINA_DEL_EXPEDIENTE,
    CriterioPendiente,
    DefinicionProcedimiento,
    ManejadorDecision,
    ParticipantesExpediente,
    SinParticipantes,
    VerificadorRequisito,
    Vocabulario,
)


class InscripcionDuplicada(RuntimeError):
    """Error de arranque: dos inscripciones para la misma clave."""


def _no_registrado(procedimiento: str) -> Conflicto:
    return Conflicto(
        f"El procedimiento {procedimiento} no tiene una definición inscrita.",
        codigo="PROCEDIMIENTO_NO_REGISTRADO",
    )


class RegistroProcedimientos:
    def __init__(self) -> None:
        self._definiciones: dict[str, DefinicionProcedimiento] = {}
        self._manejadores: dict[tuple[str, str], ManejadorDecision] = {}
        self._verificadores: dict[str, VerificadorRequisito] = {}
        self._participantes: dict[str, ParticipantesExpediente] = {}

    # --- Inscripción (al arrancar) -------------------------------------------------------------

    def inscribir_definicion(self, definicion: DefinicionProcedimiento) -> None:
        if definicion.procedimiento in self._definiciones:
            raise InscripcionDuplicada(
                f"El procedimiento {definicion.procedimiento} ya está inscrito."
            )
        self._definiciones[definicion.procedimiento] = definicion

    def inscribir_manejador(
        self, procedimiento: str, tipo: str, manejador: ManejadorDecision
    ) -> None:
        if (procedimiento, tipo) in self._manejadores:
            raise InscripcionDuplicada(f"El tipo de decisión {tipo} ya tiene manejador.")
        self._manejadores[(procedimiento, tipo)] = manejador

    def inscribir_verificador(
        self, codigo_requisito: str, verificador: VerificadorRequisito
    ) -> None:
        if codigo_requisito in self._verificadores:
            raise InscripcionDuplicada(f"El requisito {codigo_requisito} ya tiene verificador.")
        self._verificadores[codigo_requisito] = verificador

    def inscribir_participantes(
        self, procedimiento: str, participantes: ParticipantesExpediente
    ) -> None:
        if procedimiento in self._participantes:
            raise InscripcionDuplicada(
                f"Los participantes de {procedimiento} ya están inscritos."
            )
        self._participantes[procedimiento] = participantes

    # --- Consulta ------------------------------------------------------------------------------

    def definicion(self, procedimiento: str) -> DefinicionProcedimiento:
        try:
            return self._definiciones[procedimiento]
        except KeyError:
            raise _no_registrado(procedimiento) from None

    def maquina(
        self, procedimiento: str, tipo_subproceso: str | None
    ) -> tuple[str, MaquinaEstados]:
        """La máquina del expediente (sin subproceso) o la del tipo de subproceso."""
        clave = tipo_subproceso or MAQUINA_DEL_EXPEDIENTE
        maquina = self.definicion(procedimiento).maquinas().get(clave)
        if maquina is None:
            raise Conflicto(
                f"El tipo de subproceso {tipo_subproceso or '(ninguno)'} no tiene una máquina "
                f"inscrita en {procedimiento}.",
                codigo="PROCEDIMIENTO_NO_REGISTRADO",
            )
        return clave, maquina

    def validar_vocabulario(self, procedimiento: str, categoria: Vocabulario, valor: str) -> None:
        if valor in GENERICOS[categoria]:
            return
        definicion = self._definiciones.get(procedimiento)
        if definicion is None or valor not in definicion.vocabulario(categoria):
            raise ReglaNegocioViolada(
                f"El valor {valor} no está registrado para este procedimiento.",
                codigo="TIPO_NO_REGISTRADO",
                campos={categoria.value.lower(): [f"{valor} no está registrado."]},
            )

    def manejador(self, procedimiento: str, tipo: str) -> ManejadorDecision | None:
        return self._manejadores.get((procedimiento, tipo))

    def verificador(self, codigo_requisito: str) -> VerificadorRequisito:
        try:
            return self._verificadores[codigo_requisito]
        except KeyError:
            raise Conflicto(
                "No hay un verificador inscrito para este requisito; el documento no cambia.",
                codigo="VERIFICADOR_NO_REGISTRADO",
            ) from None

    def participantes(self, procedimiento: str) -> ParticipantesExpediente:
        return self._participantes.get(procedimiento, SinParticipantes())

    def procedimientos(self) -> list[str]:
        return sorted(self._definiciones)

    def todos_los_participantes(self) -> list[ParticipantesExpediente]:
        return list(self._participantes.values())

    def criterios_pendientes(self) -> list[CriterioPendiente]:
        """Estados "pendiente de recepción física" de todas las máquinas inscritas."""
        criterios = []
        for definicion in self._definiciones.values():
            for clave, maquina in definicion.maquinas().items():
                estados = maquina.estados_pendientes_de_recepcion()
                if estados:
                    criterios.append(CriterioPendiente(definicion.procedimiento, clave, estados))
        return criterios

    # --- Pruebas -------------------------------------------------------------------------------

    @contextmanager
    def aislado(self) -> Iterator["RegistroProcedimientos"]:
        """Vacía el registro durante una prueba y restaura lo inscrito al salir."""
        copia = (
            dict(self._definiciones), dict(self._manejadores), dict(self._verificadores),
            dict(self._participantes),
        )
        self._definiciones.clear()
        self._manejadores.clear()
        self._verificadores.clear()
        self._participantes.clear()
        try:
            yield self
        finally:
            self._definiciones, self._manejadores, self._verificadores, self._participantes = (
                copia
            )


REGISTRO = RegistroProcedimientos()
