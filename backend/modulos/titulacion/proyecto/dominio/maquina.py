"""Máquina del subproceso PROYECTO (T104; data-model §5.2; FR-011–FR-014; Art. 14–22).

    BORRADOR ─(envía)─▶ PENDIENTE_RECEPCION_FISICA ─(Mesa de Partes)─▶ PROYECTO_RECIBIDO
    PROYECTO_RECIBIDO ─🔒 nominación del jurado (Decano o Director)─▶ PROYECTO_EN_REVISION
    PROYECTO_EN_REVISION ─(jurado observa, ronda ≤ 2)─▶ PROYECTO_OBSERVADO
    PROYECTO_OBSERVADO ─(tesista levanta)─▶ PROYECTO_EN_REVISION      [levantamiento 7 d.h.]
    PROYECTO_EN_REVISION ─🔒 dictamen favorable─▶ PROYECTO_APROBADO
    PROYECTO_APROBADO ─🔒 acto de inscripción─▶ INSCRITO  (concluye PROYECTO; abre EJECUCION)

La etapa de dictamen del jurado se define **sin vencimiento** (`SIN_EVENTO`): el reglamento no
dice desde qué evento se cuentan los 15 días hábiles (spec, aspecto 3). Si tras la segunda ronda
subsisten observaciones, el sistema no decide (aspecto 4): no admite una tercera ronda.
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

from ...dominio.roles import DECANO, DIRECTOR, ESTUDIANTE, JURADO, MESA, PERSONAL

SUBPROCESO = "PROYECTO"
TRAMITE = "PROYECTO_TESIS"
PLAZO_LEVANTAMIENTO = "PROY_LEVANTAMIENTO"

NOMINACION = "NOMINACION_JURADO"
DICTAMEN = "DICTAMEN_PROYECTO"
INSCRIPCION = "INSCRIPCION_PROYECTO"

REGISTRAN: dict[str, frozenset[str]] = {
    NOMINACION: frozenset({DECANO, DIRECTOR}),
    DICTAMEN: frozenset({JURADO}),
    INSCRIPCION: frozenset({DECANO, PERSONAL}),
}
ESTADOS_DECISION = {
    NOMINACION: "PROYECTO_RECIBIDO",
    DICTAMEN: "PROYECTO_EN_REVISION",
    INSCRIPCION: "PROYECTO_APROBADO",
}


def maquina_proyecto() -> MaquinaEstados:
    T = TipoTransicion
    etapas = [
        DefinicionEtapa("PROY_PRESENTACION", "Registro del proyecto de tesis", ESTUDIANTE),
        DefinicionEtapa("PROY_RECEPCION", "Recepción física del proyecto", MESA),
        DefinicionEtapa("PROY_NOMINACION", "Nominación del jurado revisor", DECANO),
        DefinicionEtapa(
            "PROY_REVISION",
            "Revisión del proyecto por el jurado",
            JURADO,
            ReglaPlazo(EventoInicioPlazo.SIN_EVENTO),
        ),
        DefinicionEtapa("PROY_INSCRIPCION", "Aprobación e inscripción del proyecto", DECANO),
    ]
    estados = [
        Estado("BORRADOR", "PROY_PRESENTACION"),
        Estado("PENDIENTE_RECEPCION_FISICA", "PROY_RECEPCION", tramite_recepcion=TRAMITE),
        Estado("PROYECTO_RECIBIDO", "PROY_NOMINACION"),
        Estado("PROYECTO_EN_REVISION", "PROY_REVISION"),
        Estado("PROYECTO_OBSERVADO", "PROY_REVISION", observado=True),
        Estado("PROYECTO_APROBADO", "PROY_INSCRIPCION"),
        Estado("INSCRITO", final=True),
    ]
    transiciones = [
        Transicion(
            "ENVIAR",
            "BORRADOR",
            "PENDIENTE_RECEPCION_FISICA",
            frozenset({ESTUDIANTE}),
            T.ENVIO,
            etiqueta="Enviar proyecto de tesis",
        ),
        Transicion(
            "RECIBIR",
            "PENDIENTE_RECEPCION_FISICA",
            "PROYECTO_RECIBIDO",
            frozenset({MESA}),
            T.RECEPCION,
            etiqueta="Registrar recepción física",
        ),
        Transicion(
            "NOMINAR",
            "PROYECTO_RECIBIDO",
            "PROYECTO_EN_REVISION",
            tipo=T.DECISION,
            tipo_decision=NOMINACION,
            resultado="FAVORABLE",
            etiqueta="Registrar nominación del jurado",
        ),
        Transicion(
            "OBSERVAR",
            "PROYECTO_EN_REVISION",
            "PROYECTO_OBSERVADO",
            frozenset({JURADO}),
            T.OBSERVACION,
            parametro_plazo=PLAZO_LEVANTAMIENTO,
            etiqueta="Registrar observaciones del jurado",
        ),
        Transicion(
            "LEVANTAR",
            "PROYECTO_OBSERVADO",
            "PROYECTO_EN_REVISION",
            frozenset({ESTUDIANTE}),
            T.SUBSANACION,
            etiqueta="Presentar levantamiento de observaciones",
        ),
        Transicion(
            "DICTAMINAR",
            "PROYECTO_EN_REVISION",
            "PROYECTO_APROBADO",
            tipo=T.DECISION,
            tipo_decision=DICTAMEN,
            resultado="FAVORABLE",
            etiqueta="Registrar dictamen del jurado",
        ),
        Transicion(
            "INSCRIBIR",
            "PROYECTO_APROBADO",
            "INSCRITO",
            tipo=T.DECISION,
            tipo_decision=INSCRIPCION,
            resultado="FAVORABLE",
            etiqueta="Registrar aprobación e inscripción del proyecto",
        ),
    ]
    return MaquinaEstados(
        SUBPROCESO, "BORRADOR", estados, etapas, transiciones, max_rondas_observacion=2
    )
