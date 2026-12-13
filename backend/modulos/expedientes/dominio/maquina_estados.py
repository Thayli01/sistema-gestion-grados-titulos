"""Motor genérico de máquinas de estado del núcleo de expedientes (T041; FR-008; research R2, R5;
data-model §3, "Estados de la máquina y etapas", y §5). Python puro.

El núcleo no conoce ningún procedimiento: cada procedimiento inscribe sus máquinas (estados,
etapas, transiciones, roles, reglas de plazo, marca 🔒, estados finales, transición de
subsanación y máximo de rondas de observación) por `DefinicionProcedimiento` (aplicacion/
puertos.py). Los estados son texto validado contra la máquina inscrita.

Reglas del motor:
- Cada estado no final tiene una etapa; varios estados pueden compartirla; los finales no tienen.
- Una transición 🔒 (`TipoTransicion.DECISION`) solo se aplica al registrar una `Decision` con su
  documento: `ejecutar` la rechaza.
- La transición de subsanación solo se admite sin observaciones PENDIENTE en la etapa.
- Cada regla de plazo declara su evento de inicio y cada transición si reinicia el plazo al volver
  a la misma etapa. El motor no elige ninguna interpretación por defecto: `ReglaPlazo` exige el
  evento (research R5; spec, aspectos 3 y 17).
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    ReglaNegocioViolada,
    TransicionNoPermitida,
)

from .etapa import EstadoEtapa


class DefinicionInvalida(ValueError):
    """La máquina inscrita es incoherente. Se detecta al construirla, es decir, al arrancar."""


class EventoInicioPlazo(StrEnum):
    """Desde qué evento se cuenta el plazo de una etapa (research R5)."""

    RECEPCION_FISICA = "RECEPCION_FISICA"  # fecha oficial de la última recepción física
    TRANSICION = "TRANSICION"  # fecha de la transición que inicia la etapa
    SIN_EVENTO = "SIN_EVENTO"  # el reglamento no lo define: no se calcula vencimiento


class TipoTransicion(StrEnum):
    ORDINARIA = "ORDINARIA"  # derivar, elevar, remitir… (POST /transiciones)
    ENVIO = "ENVIO"  # el estudiante envía con los requisitos completos
    RECEPCION = "RECEPCION"  # Mesa de Partes registra la recepción física
    OBSERVACION = "OBSERVACION"  # se registran observaciones
    SUBSANACION = "SUBSANACION"  # vuelve a revisión; exige observaciones levantadas
    DECISION = "DECISION"  # 🔒: solo al registrar una Decision con su documento


TIPOS_UNICOS_POR_ORIGEN = frozenset({
    TipoTransicion.ENVIO, TipoTransicion.RECEPCION, TipoTransicion.OBSERVACION,
})


@dataclass(frozen=True)
class ReglaPlazo:
    """`parametro` es el código del `ParametroPlazo` congelado en el expediente."""

    evento_inicio: EventoInicioPlazo
    parametro: str | None = None

    def __post_init__(self) -> None:
        if self.evento_inicio is not EventoInicioPlazo.SIN_EVENTO and not self.parametro:
            raise DefinicionInvalida("Una regla de plazo con evento de inicio exige su parámetro.")


@dataclass(frozen=True)
class DefinicionEtapa:
    codigo: str
    nombre: str
    rol_responsable: str
    plazo: ReglaPlazo | None = None


@dataclass(frozen=True)
class Estado:
    codigo: str
    etapa: str | None = None
    observado: bool = False  # en este estado la etapa queda OBSERVADA
    final: bool = False
    tramite_recepcion: str | None = None  # estado "pendiente de recepción física"


@dataclass(frozen=True)
class Transicion:
    accion: str
    origen: str
    destino: str
    roles: frozenset[str] = field(default_factory=frozenset)
    tipo: TipoTransicion = TipoTransicion.ORDINARIA
    tipo_decision: str | None = None  # solo en 🔒
    resultado: str | None = None  # FAVORABLE | DESFAVORABLE | None (cualquiera), solo en 🔒
    reinicia_plazo: bool = False
    # Solo en OBSERVACION: parámetro congelado del plazo para levantar las observaciones.
    parametro_plazo: str | None = None
    etiqueta: str = ""

    @property
    def bloqueada(self) -> bool:
        return self.tipo is TipoTransicion.DECISION


@dataclass(frozen=True)
class CambioEtapa:
    """Qué hacer con las etapas al aplicar una transición (data-model §3)."""

    completar_actual: bool
    nueva: DefinicionEtapa | None
    estado_etapa: EstadoEtapa | None  # estado de la etapa nueva o de la que se mantiene
    recalcular_plazo: bool
    final: bool


class MaquinaEstados:
    def __init__(
        self,
        nombre: str,
        estado_inicial: str,
        estados: Iterable[Estado],
        etapas: Iterable[DefinicionEtapa],
        transiciones: Iterable[Transicion],
        max_rondas_observacion: int | None = None,
    ) -> None:
        self.nombre = nombre
        self.estado_inicial = estado_inicial
        self.estados = _por_clave(estados, lambda e: e.codigo, "estado")
        self.etapas = _por_clave(etapas, lambda e: e.codigo, "etapa")
        self.transiciones = tuple(transiciones)
        self.max_rondas_observacion = max_rondas_observacion
        self._validar()

    # --- Validación al construir --------------------------------------------------------------

    def _validar(self) -> None:
        if self.estado_inicial not in self.estados or self.estados[self.estado_inicial].final:
            raise DefinicionInvalida(f"{self.nombre}: estado inicial no válido.")
        if self.max_rondas_observacion is not None and self.max_rondas_observacion < 1:
            raise DefinicionInvalida(f"{self.nombre}: máximo de rondas no válido.")
        for estado in self.estados.values():
            if estado.final and (estado.etapa or estado.tramite_recepcion):
                raise DefinicionInvalida(f"{self.nombre}: el estado final {estado.codigo} "
                                         "no tiene etapa ni recepción.")
            if not estado.final and estado.etapa not in self.etapas:
                raise DefinicionInvalida(f"{self.nombre}: el estado {estado.codigo} necesita "
                                         "una etapa inscrita.")
        vistas: set[tuple[str, str]] = set()
        unicas: set[tuple[str, TipoTransicion]] = set()
        decisiones: set[tuple[str, str, str | None]] = set()
        for t in self.transiciones:
            if t.origen not in self.estados or t.destino not in self.estados:
                raise DefinicionInvalida(f"{self.nombre}: {t.accion} usa un estado no inscrito.")
            if self.estados[t.origen].final:
                raise DefinicionInvalida(f"{self.nombre}: {t.accion} sale de un estado final.")
            if (t.origen, t.accion) in vistas:
                raise DefinicionInvalida(f"{self.nombre}: {t.accion} duplicada en {t.origen}.")
            vistas.add((t.origen, t.accion))
            if t.parametro_plazo and t.tipo is not TipoTransicion.OBSERVACION:
                raise DefinicionInvalida(f"{self.nombre}: {t.accion}: solo las observaciones "
                                         "declaran plazo de levantamiento.")
            if t.bloqueada != (t.tipo_decision is not None):
                raise DefinicionInvalida(f"{self.nombre}: {t.accion}: solo las transiciones 🔒 "
                                         "llevan tipo de decisión.")
            if t.bloqueada:
                # Una decisión produce como máximo una transición por resultado.
                previas = [r for o, d, r in decisiones if (o, d) == (t.origen, t.tipo_decision)]
                if previas and (t.resultado is None or None in previas or t.resultado in previas):
                    raise DefinicionInvalida(f"{self.nombre}: decisión {t.tipo_decision} "
                                             f"ambigua en {t.origen}.")
                decisiones.add((t.origen, t.tipo_decision or "", t.resultado))
            if t.tipo in TIPOS_UNICOS_POR_ORIGEN:
                if (t.origen, t.tipo) in unicas:
                    raise DefinicionInvalida(f"{self.nombre}: dos transiciones {t.tipo} "
                                             f"desde {t.origen}.")
                unicas.add((t.origen, t.tipo))
            if (t.tipo is TipoTransicion.RECEPCION) != bool(
                self.estados[t.origen].tramite_recepcion
            ):
                raise DefinicionInvalida(f"{self.nombre}: la recepción física sale solo de un "
                                         "estado pendiente de recepción, con su trámite.")
        for estado in self.estados.values():
            if estado.tramite_recepcion and (estado.codigo, TipoTransicion.RECEPCION) not in unicas:
                raise DefinicionInvalida(f"{self.nombre}: {estado.codigo} espera recepción "
                                         "física pero no tiene la transición que la registra.")

    # --- Consultas -----------------------------------------------------------------------------

    def estado(self, codigo: str) -> Estado:
        try:
            return self.estados[codigo]
        except KeyError:
            raise ReglaNegocioViolada(
                f"El estado {codigo} no pertenece a la máquina {self.nombre}.",
                codigo="ESTADO_NO_REGISTRADO",
            ) from None

    def es_final(self, codigo: str) -> bool:
        return self.estado(codigo).final

    def etapa_de(self, codigo: str) -> DefinicionEtapa | None:
        etapa = self.estado(codigo).etapa
        return self.etapas[etapa] if etapa else None

    def tramite_pendiente(self, codigo: str) -> str | None:
        return self.estado(codigo).tramite_recepcion

    def estados_pendientes_de_recepcion(self) -> frozenset[str]:
        return frozenset(e.codigo for e in self.estados.values() if e.tramite_recepcion)

    def tramites(self) -> frozenset[str]:
        return frozenset(
            e.tramite_recepcion for e in self.estados.values() if e.tramite_recepcion
        )

    def tipos_decision(self) -> frozenset[str]:
        return frozenset(t.tipo_decision for t in self.transiciones if t.tipo_decision)

    def transicion(self, origen: str, accion: str) -> Transicion:
        self.estado(origen)
        for t in self.transiciones:
            if t.origen == origen and t.accion == accion:
                return t
        raise TransicionNoPermitida(f"La acción {accion} no está permitida en el estado {origen}.")

    def transicion_de_tipo(self, origen: str, tipo: TipoTransicion) -> Transicion:
        self.estado(origen)
        for t in self.transiciones:
            if t.origen == origen and t.tipo is tipo:
                return t
        raise TransicionNoPermitida(f"El estado {origen} no admite esta acción.")

    def transicion_por_decision(
        self, origen: str, tipo_decision: str, resultado: str
    ) -> Transicion | None:
        """La transición 🔒 que produce la decisión; None si §5 no define ninguna para ese
        resultado (la decisión se registra y el estado no cambia)."""
        self.estado(origen)
        candidatas = [
            t for t in self.transiciones
            if t.bloqueada and t.origen == origen and t.tipo_decision == tipo_decision
            and t.resultado in (None, resultado)
        ]
        return candidatas[0] if candidatas else None

    def disponibles(self, origen: str, rol: str) -> list[Transicion]:
        """Transiciones no 🔒 que el rol puede ejecutar ahora (FR-003)."""
        return [
            t for t in self.transiciones
            if t.origen == origen and not t.bloqueada and rol in t.roles
        ]

    # --- Reglas --------------------------------------------------------------------------------

    def ejecutar(
        self,
        origen: str,
        accion: str,
        rol: str,
        *,
        tipos: Iterable[TipoTransicion] = (TipoTransicion.ORDINARIA, TipoTransicion.SUBSANACION),
        observaciones_pendientes: int = 0,
    ) -> Transicion:
        """Valida una transición ejecutada por un usuario: definida en el estado actual, del
        tipo que admite la ruta, no 🔒 y con un rol autorizado por la máquina."""
        t = self.transicion(origen, accion)
        if t.bloqueada:
            raise TransicionNoPermitida(
                "Esta transición depende de una autoridad: se registra como decisión con su "
                "documento (FR-008)."
            )
        if t.tipo not in set(tipos):
            raise TransicionNoPermitida(f"La acción {accion} no se ejecuta por esta vía.")
        self.autorizar(t, rol)
        if t.tipo is TipoTransicion.SUBSANACION and observaciones_pendientes > 0:
            raise Conflicto(
                "Levante todas las observaciones pendientes antes de subsanar.",
                codigo="OBSERVACIONES_PENDIENTES",
            )
        return t

    def autorizar(self, transicion: Transicion, rol: str) -> None:
        if rol not in transicion.roles:
            raise AccesoDenegado("El rol activo no puede ejecutar esta acción en esta etapa.")

    def validar_ronda(self, rondas_previas: int) -> int:
        """Devuelve el número de la ronda nueva o falla si se alcanzó el máximo (FR-014)."""
        maximo = self.max_rondas_observacion
        if maximo is not None and rondas_previas >= maximo:
            raise TransicionNoPermitida(
                f"La etapa ya tiene el máximo de {maximo} rondas de observación.",
                codigo="MAXIMO_RONDAS_OBSERVACION",
            )
        return rondas_previas + 1

    def etapa_inicial(self) -> tuple[DefinicionEtapa, EstadoEtapa]:
        estado = self.estado(self.estado_inicial)
        etapa = self.etapas[estado.etapa or ""]
        return etapa, EstadoEtapa.OBSERVADA if estado.observado else EstadoEtapa.EN_CURSO

    def planificar(self, transicion: Transicion) -> CambioEtapa:
        origen = self.estado(transicion.origen)
        destino = self.estado(transicion.destino)
        if destino.final:
            return CambioEtapa(True, None, None, False, True)
        estado_etapa = EstadoEtapa.OBSERVADA if destino.observado else EstadoEtapa.EN_CURSO
        if destino.etapa != origen.etapa:
            return CambioEtapa(True, self.etapas[destino.etapa or ""], estado_etapa, True, False)
        return CambioEtapa(False, None, estado_etapa, transicion.reinicia_plazo, False)


def _por_clave[T](
    elementos: Iterable[T], clave: Callable[[T], str], nombre: str
) -> dict[str, T]:
    resultado: dict[str, T] = {}
    for elemento in elementos:
        k = clave(elemento)
        if k in resultado:
            raise DefinicionInvalida(f"{nombre} {k} duplicado.")
        resultado[k] = elemento
    return resultado

