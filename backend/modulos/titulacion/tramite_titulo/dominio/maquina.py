"""Máquina del subproceso TRAMITE_TITULO, uno por integrante (data-model §5.2; Art. 73–75).

    BORRADOR ─(envía; requisitos)─▶ PENDIENTE_RECEPCION_FISICA ─(Mesa)─▶ EN_DECANATO
    EN_DECANATO ─(el Decano deriva)─▶ EN_COMISION                          [5 d.h., Art. 74]
    EN_COMISION ⇄ OBSERVADO;  EN_COMISION ─🔒 dictamen─▶ EN_FACULTAD
    EN_FACULTAD ─🔒 acto administrativo─▶ EN_UNIDAD_CGT ⇄ OBSERVADO_UNIDAD
    EN_UNIDAD_CGT ─🔒 conformidad─▶ EN_CONSEJO_UNIVERSITARIO
    EN_CONSEJO_UNIVERSITARIO ─🔒 acuerdo─▶ TITULO_CONFERIDO | DENEGADO

Al concluir los trámites de todos los integrantes, el expediente pasa a CONCLUIDO.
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

from ...dominio.roles import COMISION, DECANO, ESTUDIANTE, MESA, PERSONAL, UNIDAD

SUBPROCESO = "TRAMITE_TITULO"
TRAMITE = "SOLICITUD_TITULO"
PLAZO_COMISION = "TIT_COMISION"

DICTAMEN = "DICTAMEN_TITULO"
ACTO_FACULTAD = "ACTO_FACULTAD_TITULO"
CONFORMIDAD = "CONFORMIDAD_TITULO"
ACUERDO_CU = "ACUERDO_CU_TITULO"

REGISTRAN: dict[str, frozenset[str]] = {
    DICTAMEN: frozenset({COMISION}),
    ACTO_FACULTAD: frozenset({DECANO, PERSONAL}),
    CONFORMIDAD: frozenset({UNIDAD}),
    ACUERDO_CU: frozenset({UNIDAD}),
}
ESTADOS_DECISION = {
    DICTAMEN: "EN_COMISION",
    ACTO_FACULTAD: "EN_FACULTAD",
    CONFORMIDAD: "EN_UNIDAD_CGT",
    ACUERDO_CU: "EN_CONSEJO_UNIVERSITARIO",
}


def maquina_tramite_titulo() -> MaquinaEstados:
    T = TipoTransicion
    etapas = [
        DefinicionEtapa("TIT_PRESENTACION", "Registro del expediente de título", ESTUDIANTE),
        DefinicionEtapa("TIT_RECEPCION", "Recepción física del expediente de título", MESA),
        DefinicionEtapa("TIT_DECANATO", "Derivación del Decanato a la Comisión", DECANO),
        DefinicionEtapa(
            "TIT_COMISION",
            "Dictamen de la Comisión dictaminadora",
            COMISION,
            ReglaPlazo(EventoInicioPlazo.TRANSICION, PLAZO_COMISION),
        ),
        DefinicionEtapa("TIT_FACULTAD", "Acto administrativo de la Facultad", DECANO),
        DefinicionEtapa(
            "TIT_UNIDAD", "Revisión de la Unidad de Certificación, Grados y Títulos", UNIDAD
        ),
        DefinicionEtapa("TIT_CONSEJO", "Decisión del Consejo Universitario", UNIDAD),
    ]
    estados = [
        Estado("BORRADOR", "TIT_PRESENTACION"),
        Estado("PENDIENTE_RECEPCION_FISICA", "TIT_RECEPCION", tramite_recepcion=TRAMITE),
        Estado("EN_DECANATO", "TIT_DECANATO"),
        Estado("EN_COMISION", "TIT_COMISION"),
        Estado("OBSERVADO", "TIT_COMISION", observado=True),
        Estado("EN_FACULTAD", "TIT_FACULTAD"),
        Estado("EN_UNIDAD_CGT", "TIT_UNIDAD"),
        Estado("OBSERVADO_UNIDAD", "TIT_UNIDAD", observado=True),
        Estado("EN_CONSEJO_UNIVERSITARIO", "TIT_CONSEJO"),
        Estado("TITULO_CONFERIDO", final=True),
        Estado("DENEGADO", final=True),
    ]
    transiciones = [
        Transicion(
            "ENVIAR",
            "BORRADOR",
            "PENDIENTE_RECEPCION_FISICA",
            frozenset({ESTUDIANTE}),
            T.ENVIO,
            etiqueta="Enviar expediente de título",
        ),
        Transicion(
            "RECIBIR",
            "PENDIENTE_RECEPCION_FISICA",
            "EN_DECANATO",
            frozenset({MESA}),
            T.RECEPCION,
            etiqueta="Registrar recepción física",
        ),
        Transicion(
            "DERIVAR_COMISION",
            "EN_DECANATO",
            "EN_COMISION",
            frozenset({DECANO}),
            etiqueta="Derivar a la Comisión dictaminadora",
        ),
        Transicion(
            "OBSERVAR",
            "EN_COMISION",
            "OBSERVADO",
            frozenset({COMISION}),
            T.OBSERVACION,
            etiqueta="Registrar observaciones",
        ),
        Transicion(
            "SUBSANAR",
            "OBSERVADO",
            "EN_COMISION",
            frozenset({ESTUDIANTE}),
            T.SUBSANACION,
            etiqueta="Presentar subsanación",
        ),
        Transicion(
            "DICTAMINAR",
            "EN_COMISION",
            "EN_FACULTAD",
            tipo=T.DECISION,
            tipo_decision=DICTAMEN,
            resultado="FAVORABLE",
            etiqueta="Registrar dictamen",
        ),
        Transicion(
            "REGISTRAR_ACTO",
            "EN_FACULTAD",
            "EN_UNIDAD_CGT",
            tipo=T.DECISION,
            tipo_decision=ACTO_FACULTAD,
            resultado="FAVORABLE",
            etiqueta="Registrar acto administrativo de la Facultad",
        ),
        Transicion(
            "OBSERVAR_UNIDAD",
            "EN_UNIDAD_CGT",
            "OBSERVADO_UNIDAD",
            frozenset({UNIDAD}),
            T.OBSERVACION,
            etiqueta="Registrar observaciones",
        ),
        Transicion(
            "SUBSANAR_UNIDAD",
            "OBSERVADO_UNIDAD",
            "EN_UNIDAD_CGT",
            frozenset({ESTUDIANTE}),
            T.SUBSANACION,
            etiqueta="Presentar subsanación",
        ),
        Transicion(
            "DAR_CONFORMIDAD",
            "EN_UNIDAD_CGT",
            "EN_CONSEJO_UNIVERSITARIO",
            tipo=T.DECISION,
            tipo_decision=CONFORMIDAD,
            resultado="FAVORABLE",
            etiqueta="Registrar conformidad y propuesta al Consejo Universitario",
        ),
        Transicion(
            "CONFERIR",
            "EN_CONSEJO_UNIVERSITARIO",
            "TITULO_CONFERIDO",
            tipo=T.DECISION,
            tipo_decision=ACUERDO_CU,
            resultado="FAVORABLE",
            etiqueta="Registrar acuerdo del Consejo Universitario",
        ),
        Transicion(
            "DENEGAR",
            "EN_CONSEJO_UNIVERSITARIO",
            "DENEGADO",
            tipo=T.DECISION,
            tipo_decision=ACUERDO_CU,
            resultado="DESFAVORABLE",
            etiqueta="Registrar acuerdo del Consejo Universitario",
        ),
    ]
    return MaquinaEstados(SUBPROCESO, "BORRADOR", estados, etapas, transiciones)
