"""Máquina del subproceso EJECUCION (data-model §5.2; Art. 24–26).

    EN_EJECUCION ─(presenta la tesis concluida)─▶ PENDIENTE_RECEPCION_FISICA
    PENDIENTE_RECEPCION_FISICA ─(Mesa de Partes)─▶ TESIS_RECIBIDA
    TESIS_RECIBIDA ─(la Facultad remite al jurado)─▶ TESIS_EN_REVISION  [5 d.h.]
    TESIS_EN_REVISION ─(observa, ronda ≤ 2)⇄ TESIS_OBSERVADA     [dictamen 15 d.h.]
    TESIS_EN_REVISION ─🔒 aprobación─▶ TESIS_APROBADA  (concluye EJECUCION; abre SUSTENTACION)

El plazo para levantar las observaciones de la tesis no está en los artículos disponibles: las
observaciones no calculan plazo de levantamiento.
"""

from modulos.expedientes.dominio.maquina_estados import (
    DefinicionEtapa,
    Estado,
    EventoInicioPlazo,
    MaquinaEstados,
    ReglaPlazo,
    TipoTransicion,
    Transicion,
)

from ...dominio.roles import DECANO, ESTUDIANTE, JURADO, MESA, PERSONAL

SUBPROCESO = "EJECUCION"
TRAMITE = "TESIS_CONCLUIDA"
PLAZO_REMISION = "TESIS_REMISION"
PLAZO_DICTAMEN = "TESIS_DICTAMEN"

APROBACION = "APROBACION_TESIS"
REGISTRAN = {APROBACION: frozenset({JURADO})}
ESTADOS_DECISION = {APROBACION: "TESIS_EN_REVISION"}


def maquina_ejecucion() -> MaquinaEstados:
    T = TipoTransicion
    etapas = [
        DefinicionEtapa("EJE_DESARROLLO", "Ejecución de la tesis", ESTUDIANTE),
        DefinicionEtapa("EJE_RECEPCION", "Recepción física de la tesis", MESA),
        DefinicionEtapa(
            "EJE_REMISION",
            "Remisión de la tesis al jurado",
            DECANO,
            ReglaPlazo(EventoInicioPlazo.RECEPCION_FISICA, PLAZO_REMISION),
        ),
        DefinicionEtapa(
            "EJE_REVISION",
            "Dictamen del jurado sobre la tesis",
            JURADO,
            ReglaPlazo(EventoInicioPlazo.TRANSICION, PLAZO_DICTAMEN),
        ),
    ]
    estados = [
        Estado("EN_EJECUCION", "EJE_DESARROLLO"),
        Estado("PENDIENTE_RECEPCION_FISICA", "EJE_RECEPCION", tramite_recepcion=TRAMITE),
        Estado("TESIS_RECIBIDA", "EJE_REMISION"),
        Estado("TESIS_EN_REVISION", "EJE_REVISION"),
        Estado("TESIS_OBSERVADA", "EJE_REVISION", observado=True),
        Estado("TESIS_APROBADA", final=True),
    ]
    transiciones = [
        Transicion(
            "PRESENTAR_TESIS",
            "EN_EJECUCION",
            "PENDIENTE_RECEPCION_FISICA",
            frozenset({ESTUDIANTE}),
            T.ENVIO,
            etiqueta="Presentar la tesis concluida",
        ),
        Transicion(
            "RECIBIR",
            "PENDIENTE_RECEPCION_FISICA",
            "TESIS_RECIBIDA",
            frozenset({MESA}),
            T.RECEPCION,
            etiqueta="Registrar recepción física",
        ),
        Transicion(
            "REMITIR_JURADO",
            "TESIS_RECIBIDA",
            "TESIS_EN_REVISION",
            frozenset({DECANO, PERSONAL}),
            etiqueta="Remitir la tesis al jurado",
        ),
        Transicion(
            "OBSERVAR",
            "TESIS_EN_REVISION",
            "TESIS_OBSERVADA",
            frozenset({JURADO}),
            T.OBSERVACION,
            etiqueta="Registrar observaciones del jurado",
        ),
        Transicion(
            "LEVANTAR",
            "TESIS_OBSERVADA",
            "TESIS_EN_REVISION",
            frozenset({ESTUDIANTE}),
            T.SUBSANACION,
            etiqueta="Presentar levantamiento de observaciones",
        ),
        Transicion(
            "APROBAR",
            "TESIS_EN_REVISION",
            "TESIS_APROBADA",
            tipo=T.DECISION,
            tipo_decision=APROBACION,
            resultado="FAVORABLE",
            etiqueta="Registrar dictamen de aprobación de la tesis",
        ),
    ]
    return MaquinaEstados(
        SUBPROCESO, "EN_EJECUCION", estados, etapas, transiciones, max_rondas_observacion=2
    )
