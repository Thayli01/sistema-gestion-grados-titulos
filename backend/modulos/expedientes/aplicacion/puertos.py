"""Puertos del núcleo de expedientes (T042; research R2, R19; data-model §3).

Dos grupos:
1. **Extensión por procedimiento** (research R2, "Extensión del núcleo por procedimiento"):
   `DefinicionProcedimiento`, `ManejadorDecision`, `VerificadorRequisito`,
   `ParticipantesExpediente` y `EfectoPosterior`. Cada procedimiento los inscribe en el registro
   (registro.py) desde su `infraestructura/registro.py`; `expedientes` nunca lo importa.
2. **Adaptadores de infraestructura**: repositorio, unidad de trabajo, generador de código,
   catálogos, calendario, historial y directorio de usuarios.

Los datos que cruzan los puertos son dataclasses inmutables: la aplicación no ve el ORM.
"""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from modulos.expedientes.dominio.maquina_estados import (
    DefinicionInvalida,
    MaquinaEstados,
    Transicion,
)
from modulos.plazos.dominio.calendario import CalendarioHabil

# --- Vocabulario extensible (research R2) ------------------------------------------------------


class Vocabulario(StrEnum):
    SUBPROCESO = "SUBPROCESO"
    DECISION = "DECISION"
    TRAMITE = "TRAMITE"
    ALERTA = "ALERTA"
    NOTIFICACION = "NOTIFICACION"


# Únicos valores que define el núcleo; el resto los inscribe cada procedimiento.
GENERICOS: dict[Vocabulario, frozenset[str]] = {
    Vocabulario.SUBPROCESO: frozenset(),
    Vocabulario.DECISION: frozenset(),
    Vocabulario.TRAMITE: frozenset(),
    Vocabulario.ALERTA: frozenset({"POR_VENCER", "VENCIDO"}),
    Vocabulario.NOTIFICACION: frozenset({
        "ETAPA_ASIGNADA", "OBSERVACION", "POR_VENCER", "VENCIDO", "DECISION",
    }),
}

MAQUINA_DEL_EXPEDIENTE = ""  # clave de la máquina de un procedimiento sin subprocesos


# --- Datos ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Actor:
    """Quién actúa: el usuario y su rol activo validado (research R3)."""

    usuario_id: UUID
    asignacion: Any  # identidad.dominio.permisos.Asignacion

    @property
    def rol(self) -> str:
        return str(self.asignacion.rol)


@dataclass(frozen=True)
class IntegranteDatos:
    id: UUID
    usuario_id: UUID
    orden: int
    codigo_estudiante: str = ""


@dataclass(frozen=True)
class ExpedienteDatos:
    id: UUID
    codigo: str
    procedimiento: str
    escuela_id: int
    facultad_id: int
    escuela: str
    estado: str
    subproceso_actual: str
    etapa_actual_id: UUID | None
    parametros_congelados: Mapping[str, Any]
    creado_en: datetime
    cerrado_en: datetime | None
    integrantes: tuple[IntegranteDatos, ...] = ()


@dataclass(frozen=True)
class SubprocesoDatos:
    id: UUID
    expediente_id: UUID
    tipo: str
    integrante_id: UUID | None
    integrante_usuario_id: UUID | None
    estado: str
    etapa_actual_id: UUID | None
    iniciado_en: datetime | None
    concluido_en: datetime | None

    @property
    def abierto(self) -> bool:
        return self.concluido_en is None


@dataclass(frozen=True)
class EtapaDatos:
    id: UUID
    expediente_id: UUID
    subproceso_id: UUID | None
    codigo: str
    nombre: str
    rol_responsable: str
    responsable_id: UUID | None
    estado: str
    inicio: datetime | None
    vence: datetime | None
    completada_en: datetime | None


@dataclass(frozen=True)
class DocumentoDatos:
    id: UUID
    expediente_id: UUID
    subproceso_id: UUID | None
    clase: str
    tipo_requisito_id: int | None
    tipo_requisito: str | None
    archivo: str
    nombre_archivo: str
    tipo_contenido: str
    sha256: str
    numero: str
    fecha_emision: date | None
    datos: Mapping[str, Any] | None
    verificacion_externa: str
    subido_por_id: UUID
    subido_en: datetime
    reemplazado_por_id: UUID | None

    @property
    def vigente(self) -> bool:
        return self.reemplazado_por_id is None


@dataclass(frozen=True)
class ObservacionDatos:
    id: UUID
    etapa_id: UUID
    expediente_id: UUID
    subproceso_id: UUID | None
    etapa_codigo: str
    ronda: int
    autor_id: UUID
    texto: str
    estado: str
    plazo_levantamiento: datetime | None
    levantada_en: datetime | None


@dataclass(frozen=True)
class RecepcionDatos:
    id: UUID
    expediente_id: UUID
    subproceso_id: UUID | None
    tramite: str
    numero_expediente_oficial: str
    anio: int
    fecha_oficial: datetime
    constancia_id: UUID
    registrado_por_id: UUID


@dataclass(frozen=True)
class NuevaEtapa:
    expediente_id: UUID
    subproceso_id: UUID | None
    codigo: str
    nombre: str
    rol_responsable: str
    responsable_id: UUID | None
    estado: str
    inicio: datetime | None
    vence: datetime | None


@dataclass(frozen=True)
class NuevoDocumento:
    expediente_id: UUID
    subproceso_id: UUID | None
    clase: str
    tipo_requisito_id: int | None
    archivo: str
    nombre_archivo: str
    tipo_contenido: str
    sha256: str
    numero: str
    fecha_emision: date | None
    datos: Mapping[str, Any] | None
    verificacion_externa: str
    subido_por_id: UUID


@dataclass(frozen=True)
class RegistroVisible:
    """Registro de auditoría leído para el historial o la auditoría técnica."""

    id: UUID
    fecha_hora: datetime
    usuario_id: UUID | None
    rol_activo: str
    accion: str
    entidad: str
    entidad_id: str
    resumen: Mapping[str, Any]


@dataclass(frozen=True)
class AmbitoConsulta:
    """Qué expedientes puede ver el rol activo en la bandeja (research R4)."""

    institucional: bool = False
    facultad_id: int | None = None
    escuela_id: int | None = None
    integrante_usuario_id: UUID | None = None
    expediente_ids: frozenset[UUID] | None = None  # ASESOR y JURADO: solo estos


@dataclass(frozen=True)
class FiltroBandeja:
    procedimiento: str | None = None
    subproceso: str | None = None
    estado: str | None = None
    vencidos: bool | None = None
    buscar: str | None = None
    pagina: int = 1
    por_pagina: int = 20


@dataclass(frozen=True)
class FilaBandeja:
    expediente: ExpedienteDatos
    subproceso: SubprocesoDatos | None
    etapa: EtapaDatos | None
    numero_expediente_oficial: str | None


@dataclass(frozen=True)
class CriterioPendiente:
    """Un estado "pendiente de recepción física" de una máquina inscrita."""

    procedimiento: str
    maquina: str  # MAQUINA_DEL_EXPEDIENTE o tipo de subproceso
    estados: frozenset[str]


# --- Extensión por procedimiento -------------------------------------------------------------


class ContextoEfecto(Protocol):
    """Lo que el núcleo ofrece a un efecto posterior, dentro de la misma transacción."""

    expediente_id: UUID
    subproceso_id: UUID | None
    transicion: Transicion

    def integrantes(self) -> list[IntegranteDatos]: ...

    def subprocesos(self) -> list[SubprocesoDatos]: ...

    def abrir_subproceso(self, tipo: str, integrante_id: UUID | None = None) -> UUID: ...

    def concluir_subproceso(self, subproceso_id: UUID) -> None: ...

    def cambiar_estado_general(self, estado: str) -> None: ...


class EfectoPosterior(Protocol):
    """Acción del procedimiento tras una transición concreta (research R2). Debe ser
    idempotente: si lo que crea ya existe, no lo duplica. Si falla, no se guarda nada."""

    def aplicar(self, contexto: ContextoEfecto) -> None: ...


@dataclass(frozen=True)
class ContextoDecision:
    expediente: ExpedienteDatos
    subproceso: SubprocesoDatos | None
    etapa: EtapaDatos
    tipo: str
    resultado: str
    documento_id: UUID
    actor: Actor


class ManejadorDecision(Protocol):
    """Lógica propia del procedimiento para un tipo de decisión (hoy, RESOLUCION_CAMBIO)."""

    campos_adicionales: frozenset[str]

    def validar(self, contexto: ContextoDecision, campos: Mapping[str, Any]) -> None: ...

    def aplicar(
        self, contexto: ContextoDecision, decision_id: UUID, campos: Mapping[str, Any]
    ) -> None: ...


class VerificadorRequisito(Protocol):
    """Verifica un requisito con un servicio externo. Devuelve VERIFICADO o RECHAZADO; si el
    servicio no responde, lanza `ServicioExternoNoDisponible`."""

    def verificar(self, documento: DocumentoDatos) -> str: ...


class ParticipantesExpediente(Protocol):
    """ASESOR y JURADO de un expediente, y expedientes de un usuario con ese rol."""

    def participantes(self, expediente_id: UUID, rol: str) -> frozenset[UUID]: ...

    def expedientes_de(self, usuario_id: UUID, rol: str) -> frozenset[UUID]: ...


class SinParticipantes:
    """Sin inscripción, la lista es vacía (data-model §3)."""

    def participantes(self, expediente_id: UUID, rol: str) -> frozenset[UUID]:
        return frozenset()

    def expedientes_de(self, usuario_id: UUID, rol: str) -> frozenset[UUID]:
        return frozenset()


@dataclass(frozen=True)
class ReglaDecision:
    """Quién puede registrar un tipo de decisión y en qué estados (research R4)."""

    tipo: str
    roles: frozenset[str]
    estados: frozenset[str]
    maquina: str = MAQUINA_DEL_EXPEDIENTE
    requiere_manejador: bool = False


@dataclass(frozen=True)
class EfectoInscrito:
    maquina: str
    accion: str
    efecto: EfectoPosterior


@dataclass(frozen=True)
class DefinicionProcedimiento:
    """Lo que un procedimiento aporta al núcleo (research R2). Sin subprocesos, `maquina` rige
    el estado del expediente; con subprocesos, cada tipo tiene su máquina y el expediente lleva
    un estado general de `estados_generales`, que cambian los efectos posteriores."""

    procedimiento: str
    maquina: MaquinaEstados | None = None
    subprocesos: Mapping[str, MaquinaEstados] = field(default_factory=dict)
    estado_general_inicial: str = ""
    estados_generales: frozenset[str] = frozenset()
    estados_generales_finales: frozenset[str] = frozenset()
    decisiones: tuple[ReglaDecision, ...] = ()
    tipos_alerta: frozenset[str] = frozenset()
    tipos_notificacion: frozenset[str] = frozenset()
    efectos: tuple[EfectoInscrito, ...] = ()
    # Requisitos cuya presentación no equivale a cumplimiento validado: código → nota que el
    # detalle muestra junto al requisito (p. ej. Art. 73 f) y l) de titulación).
    requisitos_por_validar: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if (self.maquina is None) == (not self.subprocesos):
            raise DefinicionInvalida(
                f"{self.procedimiento}: declare una máquina o tipos de subproceso, no ambos."
            )
        if self.subprocesos and self.estado_general_inicial not in self.estados_generales:
            raise DefinicionInvalida(f"{self.procedimiento}: estado general inicial no válido.")
        claves = [(d.tipo, d.maquina) for d in self.decisiones]
        if len(claves) != len(set(claves)):
            raise DefinicionInvalida(f"{self.procedimiento}: tipo de decisión duplicado.")
        for regla in self.decisiones:
            maquina = self._maquina(regla.maquina)
            if maquina is None:
                raise DefinicionInvalida(f"{self.procedimiento}: {regla.tipo} usa una máquina "
                                         "no inscrita.")
            if not regla.estados or not regla.estados <= set(maquina.estados):
                raise DefinicionInvalida(f"{self.procedimiento}: {regla.tipo} con estados no "
                                         "inscritos.")
            if not regla.roles:
                raise DefinicionInvalida(f"{self.procedimiento}: {regla.tipo} sin roles.")
            if not regla.requiere_manejador and regla.tipo not in maquina.tipos_decision():
                raise DefinicionInvalida(f"{self.procedimiento}: {regla.tipo} no produce "
                                         "ninguna transición 🔒 y no declara manejador.")
        for maquina_clave, maquina in self.maquinas().items():
            sin_regla = maquina.tipos_decision() - {
                d.tipo for d in self.decisiones if d.maquina == maquina_clave
            }
            if sin_regla:
                raise DefinicionInvalida(f"{self.procedimiento}: falta la regla de las "
                                         f"decisiones {sorted(sin_regla)}.")
        vistos: set[tuple[str, str]] = set()
        for inscrito in self.efectos:
            maquina = self._maquina(inscrito.maquina)
            if maquina is None or not any(
                t.accion == inscrito.accion for t in maquina.transiciones
            ):
                raise DefinicionInvalida(f"{self.procedimiento}: efecto sobre una transición "
                                         "no inscrita.")
            clave = (inscrito.maquina, inscrito.accion)
            if clave in vistos:
                raise DefinicionInvalida(f"{self.procedimiento}: dos efectos posteriores para "
                                         f"la transición {inscrito.accion}.")
            vistos.add(clave)

    def _maquina(self, clave: str) -> MaquinaEstados | None:
        return self.maquinas().get(clave)

    def maquinas(self) -> dict[str, MaquinaEstados]:
        if self.maquina is not None:
            return {MAQUINA_DEL_EXPEDIENTE: self.maquina}
        return dict(self.subprocesos)

    def vocabulario(self, categoria: Vocabulario) -> frozenset[str]:
        if categoria is Vocabulario.SUBPROCESO:
            return frozenset(self.subprocesos)
        if categoria is Vocabulario.DECISION:
            return frozenset(d.tipo for d in self.decisiones)
        if categoria is Vocabulario.TRAMITE:
            return frozenset().union(*(m.tramites() for m in self.maquinas().values()))
        if categoria is Vocabulario.ALERTA:
            return self.tipos_alerta
        return self.tipos_notificacion

    def regla_decision(self, tipo: str, maquina: str) -> ReglaDecision | None:
        return next(
            (d for d in self.decisiones if (d.tipo, d.maquina) == (tipo, maquina)), None
        )

    def requiere_manejador(self, tipo: str) -> bool:
        return any(d.requiere_manejador for d in self.decisiones if d.tipo == tipo)

    def efecto(self, maquina: str, accion: str) -> EfectoPosterior | None:
        return next(
            (e.efecto for e in self.efectos if (e.maquina, e.accion) == (maquina, accion)), None
        )

    def parametros_de_plazo(self) -> frozenset[str]:
        codigos: set[str] = set()
        for maquina in self.maquinas().values():
            codigos |= {
                e.plazo.parametro for e in maquina.etapas.values()
                if e.plazo is not None and e.plazo.parametro
            }
            codigos |= {t.parametro_plazo for t in maquina.transiciones if t.parametro_plazo}
        return frozenset(codigos)


# --- Infraestructura ---------------------------------------------------------------------------


class UnidadTrabajo(Protocol):
    def transaccion(self) -> AbstractContextManager[None]: ...


class GeneradorCodigoExpediente(Protocol):
    """Código `BAC-AAAA-NNNNNN` o `TIT-AAAA-NNNNNN` en la transacción de creación (R19)."""

    def generar(self, procedimiento: str) -> str: ...


class LectorParametros(Protocol):
    """Catálogos vigentes para congelar en el expediente al crearlo (research R5)."""

    def requisitos(self, procedimiento: str, escuela_id: int) -> list[dict[str, Any]]: ...

    def plazo(self, codigo: str, escuela_id: int) -> dict[str, Any] | None: ...


class ProveedorCalendario(Protocol):
    def calendario(self) -> CalendarioHabil: ...


class LectorHistorial(Protocol):
    def registros(self, expediente_id: UUID) -> list[RegistroVisible]: ...


class DirectorioUsuarios(Protocol):
    def nombres(self, usuario_ids: Sequence[UUID]) -> dict[UUID, str]: ...


class ResponsablesRol(Protocol):
    """Usuarios con un rol vigente en el ámbito de un expediente (FR-024)."""

    def usuarios(
        self, rol: str, facultad_id: object | None, escuela_id: object | None
    ) -> frozenset[UUID]: ...


class RepositorioExpedientes(Protocol):
    # Expedientes
    def obtener(self, expediente_id: UUID) -> ExpedienteDatos | None: ...

    def obtener_para_modificar(self, expediente_id: UUID) -> ExpedienteDatos | None:
        """Bloquea la fila (`SELECT … FOR UPDATE`) con `lock_timeout`; si se supera, lanza
        `ExpedienteOcupado`. Siempre antes que el subproceso."""
        ...

    def crear_expediente(
        self, *, codigo: str, procedimiento: str, escuela_id: int, estado: str,
        parametros_congelados: Mapping[str, Any], estudiantes: Sequence[UUID], creado_en: datetime,
    ) -> UUID: ...

    def guardar_expediente(self, expediente_id: UUID, **campos: Any) -> None:
        """Campos: estado, etapa_actual_id, subproceso_actual, cerrado_en."""
        ...

    # Subprocesos
    def subprocesos(self, expediente_id: UUID) -> list[SubprocesoDatos]: ...

    def subproceso_para_modificar(self, subproceso_id: UUID) -> SubprocesoDatos: ...

    def crear_subproceso(
        self, *, expediente_id: UUID, tipo: str, integrante_id: UUID | None, estado: str,
        iniciado_en: datetime,
    ) -> UUID: ...

    def guardar_subproceso(self, subproceso_id: UUID, **campos: Any) -> None:
        """Campos: estado, etapa_actual_id, concluido_en."""
        ...

    # Etapas
    def etapa(self, etapa_id: UUID) -> EtapaDatos | None: ...

    def etapas(self, expediente_id: UUID) -> list[EtapaDatos]: ...

    def crear_etapa(self, nueva: NuevaEtapa) -> UUID: ...

    def actualizar_etapa(self, etapa_id: UUID, **campos: Any) -> None: ...

    # Documentos
    def documento(self, documento_id: UUID) -> DocumentoDatos | None: ...

    def documentos(self, expediente_id: UUID) -> list[DocumentoDatos]: ...

    def requisito_vigente(
        self, expediente_id: UUID, subproceso_id: UUID | None, tipo_requisito_id: int
    ) -> DocumentoDatos | None: ...

    def crear_documento(self, nuevo: NuevoDocumento, reemplaza_a: UUID | None = None) -> UUID: ...

    def actualizar_verificacion(self, documento_id: UUID, estado: str) -> None: ...

    # Observaciones
    def observacion(self, observacion_id: UUID) -> ObservacionDatos | None: ...

    def observaciones(self, expediente_id: UUID) -> list[ObservacionDatos]: ...

    def rondas(self, etapa_id: UUID) -> int: ...

    def pendientes_en_etapa(self, etapa_id: UUID) -> int: ...

    def crear_observaciones(
        self, *, etapa_id: UUID, ronda: int, autor_id: UUID, textos: Sequence[str],
        plazo_levantamiento: datetime | None, creada_en: datetime,
    ) -> list[UUID]: ...

    def levantar_observacion(
        self, observacion_id: UUID, *, en: datetime, comentario: str,
        documento_id: UUID | None,
    ) -> None: ...

    # Decisiones y recepciones
    def crear_decision(
        self, *, expediente_id: UUID, etapa_id: UUID, tipo: str, resultado: str,
        documento_id: UUID, registrada_por_id: UUID, rol_activo: str, registrada_en: datetime,
    ) -> UUID:
        """Lanza `Conflicto(DECISION_DUPLICADA)` si la base rechaza la unicidad."""
        ...

    def crear_recepcion(
        self, *, expediente_id: UUID, subproceso_id: UUID | None, tramite: str, numero: str,
        fecha_oficial: datetime, constancia_id: UUID, registrado_por_id: UUID,
        registrada_en: datetime,
    ) -> UUID:
        """Lanza `Conflicto(RECEPCION_DUPLICADA)` si el número oficial ya existe en el año."""
        ...

    def recepciones(self, expediente_id: UUID) -> list[RecepcionDatos]: ...

    def ultima_recepcion(
        self, expediente_id: UUID, subproceso_id: UUID | None
    ) -> RecepcionDatos | None: ...

    # Consultas
    def bandeja(
        self, ambito: AmbitoConsulta, filtro: FiltroBandeja, ahora: datetime
    ) -> tuple[int, list[FilaBandeja]]: ...

    def pendientes_recepcion(
        self, ambito: AmbitoConsulta, criterios: Sequence[CriterioPendiente]
    ) -> list[FilaBandeja]: ...

