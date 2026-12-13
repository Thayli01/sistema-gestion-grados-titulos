"""Procedimiento de prueba del núcleo de expedientes (T020, T046, T168, T169, T181).

No es bachiller ni titulación: es una máquina ficticia que usa los dos procedimientos
institucionales solo como clave de inscripción, dentro de `REGISTRO.aislado()`. Sus estados,
tipos de decisión y trámites son valores de prueba. No contiene ninguna regla del reglamento.
"""

from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from modulos.compartido.aplicacion.puertos import EventoAuditoria, NotificacionSaliente
from modulos.expedientes.aplicacion.casos_uso import Dependencias
from modulos.expedientes.aplicacion.puertos import (
    DefinicionProcedimiento,
    EfectoInscrito,
    ExpedienteDatos,
    IntegranteDatos,
    ReglaDecision,
    SubprocesoDatos,
)
from modulos.expedientes.aplicacion.registro import RegistroProcedimientos
from modulos.expedientes.dominio.maquina_estados import (
    DefinicionEtapa,
    Estado,
    EventoInicioPlazo,
    MaquinaEstados,
    ReglaPlazo,
    TipoTransicion,
    Transicion,
)
from modulos.plazos.dominio.calendario import CalendarioHabil

PROC_SIMPLE = "BACHILLER"  # clave de inscripción del procedimiento de prueba sin subprocesos
PROC_SUB = "TITULACION_TESIS"  # clave del procedimiento de prueba con subprocesos

ESTUDIANTE, MESA, DIRECTOR = "ESTUDIANTE", "MESA_PARTES", "DIRECTOR_ESCUELA"
COMISION, PERSONAL, DECANO = "COMISION_DICTAMINADORA", "PERSONAL_ADMINISTRATIVO", "DECANO"


def maquina_prueba(
    nombre: str = "PRUEBA",
    evento_revision: EventoInicioPlazo = EventoInicioPlazo.RECEPCION_FISICA,
    tramite: str = "TRAMITE_PRUEBA",
    max_rondas: int | None = 2,
) -> MaquinaEstados:
    """BORRADOR → PENDIENTE_RECEPCION → EN_REVISION ⇄ OBSERVADO → EN_COMISION → 🔒 APROBADO |
    DENEGADO, y EN_COMISION → 🔒 ACTO → EN_ACTO → 🔒 CIERRE → CERRADO."""
    etapas = [
        DefinicionEtapa("E_PRESENTACION", "Presentación", ESTUDIANTE),
        DefinicionEtapa("E_RECEPCION", "Recepción física", MESA),
        DefinicionEtapa(
            "E_REVISION", "Revisión", DIRECTOR, ReglaPlazo(evento_revision, "P_REVISION")
        ),
        DefinicionEtapa(
            "E_COMISION", "Comisión", COMISION,
            ReglaPlazo(EventoInicioPlazo.TRANSICION, "P_COMISION"),
        ),
        DefinicionEtapa("E_ACTO", "Acto", PERSONAL, ReglaPlazo(EventoInicioPlazo.SIN_EVENTO)),
    ]
    estados = [
        Estado("BORRADOR", "E_PRESENTACION"),
        Estado("PENDIENTE_RECEPCION", "E_RECEPCION", tramite_recepcion=tramite),
        Estado("EN_REVISION", "E_REVISION"),
        Estado("OBSERVADO", "E_REVISION", observado=True),
        Estado("EN_COMISION", "E_COMISION"),
        Estado("EN_ACTO", "E_ACTO"),
        Estado("APROBADO", final=True),
        Estado("DENEGADO", final=True),
        Estado("CERRADO", final=True),
    ]
    T = TipoTransicion
    transiciones = [
        Transicion("ENVIAR", "BORRADOR", "PENDIENTE_RECEPCION", frozenset({ESTUDIANTE}), T.ENVIO),
        Transicion("RECIBIR", "PENDIENTE_RECEPCION", "EN_REVISION", frozenset({MESA}),
                   T.RECEPCION),
        Transicion("OBSERVAR", "EN_REVISION", "OBSERVADO", frozenset({DIRECTOR, PERSONAL}),
                   T.OBSERVACION, parametro_plazo="P_LEVANTAMIENTO"),
        Transicion("SUBSANAR", "OBSERVADO", "EN_REVISION", frozenset({ESTUDIANTE}),
                   T.SUBSANACION),
        Transicion("DERIVAR", "EN_REVISION", "EN_COMISION", frozenset({DIRECTOR}),
                   etiqueta="Derivar a la comisión"),
        Transicion("DICTAMINAR_FAV", "EN_COMISION", "APROBADO", tipo=T.DECISION,
                   tipo_decision="DICTAMEN_PRUEBA", resultado="FAVORABLE"),
        Transicion("DICTAMINAR_DESF", "EN_COMISION", "DENEGADO", tipo=T.DECISION,
                   tipo_decision="DICTAMEN_PRUEBA", resultado="DESFAVORABLE"),
        Transicion("PASAR_A_ACTO", "EN_COMISION", "EN_ACTO", tipo=T.DECISION,
                   tipo_decision="ACTO_PRUEBA"),
        Transicion("CERRAR", "EN_ACTO", "CERRADO", tipo=T.DECISION, tipo_decision="CIERRE_PRUEBA"),
    ]
    return MaquinaEstados(nombre, "BORRADOR", estados, etapas, transiciones, max_rondas)


def reglas_decision(maquina: str = "") -> tuple[ReglaDecision, ...]:
    return (
        ReglaDecision("DICTAMEN_PRUEBA", frozenset({COMISION}), frozenset({"EN_COMISION"}),
                      maquina),
        ReglaDecision("ACTO_PRUEBA", frozenset({PERSONAL}), frozenset({"EN_COMISION"}), maquina),
        ReglaDecision("CIERRE_PRUEBA", frozenset({DECANO}), frozenset({"EN_ACTO"}), maquina),
        ReglaDecision("CAMBIO_PRUEBA", frozenset({DIRECTOR}),
                      frozenset({"EN_REVISION", "EN_COMISION"}), maquina, requiere_manejador=True),
    )


def definicion_simple(
    efectos: tuple[EfectoInscrito, ...] = (), **opciones: Any
) -> DefinicionProcedimiento:
    return DefinicionProcedimiento(
        PROC_SIMPLE, maquina=maquina_prueba(**opciones), decisiones=reglas_decision(),
        tipos_alerta=frozenset({"ALERTA_PRUEBA"}),
        tipos_notificacion=frozenset({"NOTIFICACION_PRUEBA"}), efectos=efectos,
    )


def definicion_con_subprocesos(
    efectos: tuple[EfectoInscrito, ...] = (),
) -> DefinicionProcedimiento:
    return DefinicionProcedimiento(
        PROC_SUB,
        subprocesos={
            "FASE_A": maquina_prueba("FASE_A", tramite="TRAMITE_FASE_A"),
            "FASE_B": maquina_prueba("FASE_B", tramite="TRAMITE_FASE_B"),
        },
        estado_general_inicial="EN_FASE_A",
        estados_generales=frozenset({"EN_FASE_A", "EN_FASE_B", "CONCLUIDO"}),
        estados_generales_finales=frozenset({"CONCLUIDO"}),
        decisiones=reglas_decision("FASE_A") + reglas_decision("FASE_B"),
        efectos=efectos,
    )


# --- Dobles para pruebas unitarias ---------------------------------------------------------------


class RepositorioEspia:
    """Repositorio en memoria mínimo: responde las lecturas que se le preparan y registra
    cualquier otra llamada como escritura (para comprobar que un rechazo no guarda nada)."""

    def __init__(
        self, expediente: ExpedienteDatos, subprocesos: list[SubprocesoDatos] | None = None,
        documento: Any = None,
    ) -> None:
        self._expediente = expediente
        self._subprocesos = subprocesos or []
        self._documento = documento
        self.escrituras: list[str] = []

    def obtener(self, expediente_id: UUID) -> ExpedienteDatos | None:
        return self._expediente if expediente_id == self._expediente.id else None

    obtener_para_modificar = obtener

    def subprocesos(self, expediente_id: UUID) -> list[SubprocesoDatos]:
        return list(self._subprocesos)

    def subproceso_para_modificar(self, subproceso_id: UUID) -> SubprocesoDatos:
        return next(s for s in self._subprocesos if s.id == subproceso_id)

    def documento(self, documento_id: UUID) -> Any:
        return self._documento

    def __getattr__(self, nombre: str) -> Any:
        def escribir(*args: Any, **kwargs: Any) -> None:
            self.escrituras.append(nombre)

        return escribir


class AuditorEnMemoria:
    def __init__(self) -> None:
        self.eventos: list[EventoAuditoria] = []

    def registrar(self, evento: EventoAuditoria) -> None:
        self.eventos.append(evento)


class CanalEnMemoria:
    def __init__(self) -> None:
        self.enviadas: list[NotificacionSaliente] = []

    def enviar(self, notificacion: NotificacionSaliente) -> None:
        self.enviadas.append(notificacion)


class RelojFijo:
    def __init__(self, ahora: datetime) -> None:
        self.momento = ahora

    def ahora(self) -> datetime:
        return self.momento


class _Uow:
    def transaccion(self) -> Any:
        return nullcontext()


class _Calendario:
    def calendario(self) -> CalendarioHabil:
        return CalendarioHabil([])


def dependencias_unitarias(
    repositorio: Any, registro: RegistroProcedimientos
) -> tuple[Dependencias, AuditorEnMemoria, CanalEnMemoria]:
    auditor, canal = AuditorEnMemoria(), CanalEnMemoria()
    dependencias = Dependencias(
        repositorio=repositorio, registro=registro, unidad_trabajo=_Uow(), auditor=auditor,
        reloj=RelojFijo(datetime(2026, 12, 14, 15, 0, tzinfo=UTC)), canal=canal,
        calendario=_Calendario(), almacen=None,  # type: ignore[arg-type]
        parametros=None, generador=None, historial=None, directorio=None,  # type: ignore[arg-type]
    )
    return dependencias, auditor, canal


def expediente_datos(
    procedimiento: str = PROC_SIMPLE, estado: str = "EN_COMISION", **extra: Any
) -> ExpedienteDatos:
    usuario = extra.pop("usuario_estudiante", uuid4())
    valores: dict[str, Any] = {
        "id": uuid4(), "codigo": "BAC-2026-000001", "procedimiento": procedimiento,
        "escuela_id": 10, "facultad_id": 1, "escuela": "Escuela Ficticia", "estado": estado,
        "subproceso_actual": "", "etapa_actual_id": uuid4(), "parametros_congelados": {},
        "creado_en": datetime(2026, 12, 1, tzinfo=UTC), "cerrado_en": None,
        "integrantes": (IntegranteDatos(uuid4(), usuario, 1),),
    }
    valores.update(extra)
    return ExpedienteDatos(**valores)


@contextmanager
def registro_con(*definiciones: DefinicionProcedimiento) -> Iterator[RegistroProcedimientos]:
    registro = RegistroProcedimientos()
    for definicion in definiciones:
        registro.inscribir_definicion(definicion)
    yield registro


FECHA = date(2026, 12, 10)
