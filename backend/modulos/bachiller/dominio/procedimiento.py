"""Máquina de estados del grado de bachiller (T067; data-model §5.1; FR-009, FR-010; Art. 10–12).

    BORRADOR ─(estudiante envía, requisitos completos)─▶ PENDIENTE_RECEPCION_FISICA
    PENDIENTE_RECEPCION_FISICA ─(Mesa de Partes registra la recepción)─▶ EN_ESCUELA
    EN_ESCUELA ─(Director deriva)─▶ EN_COMISION
    EN_COMISION ─(observa)─▶ OBSERVADO ─(estudiante subsana)─▶ EN_COMISION
    EN_COMISION ─🔒 dictamen─▶ DICTAMINADO
    DICTAMINADO ─(Director eleva)─▶ EN_FACULTAD
    EN_FACULTAD ─🔒 acto administrativo─▶ EN_UNIDAD_CGT
    EN_UNIDAD_CGT ─(observa)─▶ OBSERVADO_UNIDAD ─(subsana)─▶ EN_UNIDAD_CGT
    EN_UNIDAD_CGT ─🔒 conformidad─▶ EN_CONSEJO_UNIVERSITARIO
    EN_CONSEJO_UNIVERSITARIO ─🔒 acuerdo─▶ GRADO_CONFERIDO | DENEGADO

Plazos (Art. 11–12):
- Escuela: 05 días hábiles para tramitar el expediente a la Comisión dictaminadora (Art. 11). El
  texto no permite fijar con certeza desde qué evento se cuentan: la etapa no calcula
  vencimiento (`SIN_EVENTO`) y el detalle muestra el aviso ASPECTO_17.
- Comisión: 05 días hábiles para emitir el dictamen desde que recibe el expediente (Art. 11), es
  decir, desde la derivación (parámetro BAC_COMISION).
- Facultad: 07 días hábiles desde la recepción del dictamen para elevar el expediente a la Unidad
  de Certificación, Grados y Títulos (Art. 12), es decir, desde que el Director lo tramita al
  Decanato (parámetro BAC_FACULTAD).

Decisiones (🔒; FR-008): solo ocurren al registrar la decisión con su documento; el sistema nunca
decide por las autoridades.
- El dictamen de la Comisión, la aprobación en Consejo de Facultad (con la que la Facultad eleva
  el expediente a la Unidad) y la revisión y propuesta de la Unidad al Consejo Universitario
  solo hacen avanzar el expediente si son favorables. Con resultado desfavorable la decisión
  queda registrada con su documento y el estado no cambia: los Art. 11–12 no dicen qué sigue.
- La conformidad de la Unidad no otorga el grado: el otorgamiento es el acuerdo del Consejo
  Universitario (GRADO_CONFERIDO o DENEGADO).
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

PROCEDIMIENTO = "BACHILLER"
TRAMITE = "SOLICITUD_BACHILLER"
PLAZO_COMISION = "BAC_COMISION"
PLAZO_FACULTAD = "BAC_FACULTAD"

ESTUDIANTE = "ESTUDIANTE"
MESA = "MESA_PARTES"
DIRECTOR = "DIRECTOR_ESCUELA"
COMISION = "COMISION_DICTAMINADORA"
DECANO = "DECANO"
PERSONAL = "PERSONAL_ADMINISTRATIVO"
UNIDAD = "UNIDAD_CGT"

DICTAMEN = "DICTAMEN_COMISION"
ACTO_FACULTAD = "ACTO_FACULTAD"
CONFORMIDAD = "CONFORMIDAD_UNIDAD_CGT"
ACUERDO_CU = "ACUERDO_CONSEJO_UNIVERSITARIO"

# Quién registra cada decisión (registro documental; spec, supuestos: las decisiones de órganos
# colegiados que no son usuarios las registra el Personal administrativo de la Facultad o la
# Unidad de Certificación, Grados y Títulos, según corresponda).
REGISTRAN: dict[str, frozenset[str]] = {
    DICTAMEN: frozenset({COMISION}),
    ACTO_FACULTAD: frozenset({DECANO, PERSONAL}),
    CONFORMIDAD: frozenset({UNIDAD}),
    ACUERDO_CU: frozenset({UNIDAD}),
}


def maquina_bachiller() -> MaquinaEstados:
    T = TipoTransicion
    etapas = [
        DefinicionEtapa("BAC_PRESENTACION", "Registro de la solicitud", ESTUDIANTE),
        DefinicionEtapa("BAC_RECEPCION", "Recepción física por Mesa de Partes", MESA),
        DefinicionEtapa(
            "BAC_ESCUELA",
            "Trámite de la Escuela Profesional a la Comisión dictaminadora",
            DIRECTOR,
            ReglaPlazo(EventoInicioPlazo.SIN_EVENTO),
        ),
        DefinicionEtapa(
            "BAC_COMISION",
            "Dictamen de la Comisión dictaminadora",
            COMISION,
            ReglaPlazo(EventoInicioPlazo.TRANSICION, PLAZO_COMISION),
        ),
        DefinicionEtapa("BAC_ELEVACION", "Trámite del dictamen al Decanato", DIRECTOR),
        DefinicionEtapa(
            "BAC_FACULTAD",
            "Aprobación en Consejo de Facultad y elevación a la Unidad",
            DECANO,
            ReglaPlazo(EventoInicioPlazo.TRANSICION, PLAZO_FACULTAD),
        ),
        DefinicionEtapa(
            "BAC_UNIDAD", "Revisión de la Unidad de Certificación, Grados y Títulos", UNIDAD
        ),
        DefinicionEtapa("BAC_CONSEJO", "Decisión del Consejo Universitario", UNIDAD),
    ]
    estados = [
        Estado("BORRADOR", "BAC_PRESENTACION"),
        Estado("PENDIENTE_RECEPCION_FISICA", "BAC_RECEPCION", tramite_recepcion=TRAMITE),
        Estado("EN_ESCUELA", "BAC_ESCUELA"),
        Estado("EN_COMISION", "BAC_COMISION"),
        Estado("OBSERVADO", "BAC_COMISION", observado=True),
        Estado("DICTAMINADO", "BAC_ELEVACION"),
        Estado("EN_FACULTAD", "BAC_FACULTAD"),
        Estado("EN_UNIDAD_CGT", "BAC_UNIDAD"),
        Estado("OBSERVADO_UNIDAD", "BAC_UNIDAD", observado=True),
        Estado("EN_CONSEJO_UNIVERSITARIO", "BAC_CONSEJO"),
        Estado("GRADO_CONFERIDO", final=True),
        Estado("DENEGADO", final=True),
    ]
    transiciones = [
        Transicion(
            "ENVIAR",
            "BORRADOR",
            "PENDIENTE_RECEPCION_FISICA",
            frozenset({ESTUDIANTE}),
            T.ENVIO,
            etiqueta="Enviar solicitud",
        ),
        Transicion(
            "RECIBIR",
            "PENDIENTE_RECEPCION_FISICA",
            "EN_ESCUELA",
            frozenset({MESA}),
            T.RECEPCION,
            etiqueta="Registrar recepción física",
        ),
        Transicion(
            "DERIVAR_COMISION",
            "EN_ESCUELA",
            "EN_COMISION",
            frozenset({DIRECTOR}),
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
            "DICTAMINADO",
            tipo=T.DECISION,
            tipo_decision=DICTAMEN,
            resultado="FAVORABLE",
            etiqueta="Registrar dictamen",
        ),
        Transicion(
            "ELEVAR_DECANATO",
            "DICTAMINADO",
            "EN_FACULTAD",
            frozenset({DIRECTOR}),
            etiqueta="Tramitar el dictamen al Decanato",
        ),
        Transicion(
            "REGISTRAR_ACTO",
            "EN_FACULTAD",
            "EN_UNIDAD_CGT",
            tipo=T.DECISION,
            tipo_decision=ACTO_FACULTAD,
            resultado="FAVORABLE",
            etiqueta="Registrar aprobación en Consejo de Facultad",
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
            etiqueta="Registrar revisión y propuesta al Consejo Universitario",
        ),
        Transicion(
            "CONFERIR",
            "EN_CONSEJO_UNIVERSITARIO",
            "GRADO_CONFERIDO",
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
    return MaquinaEstados(PROCEDIMIENTO, "BORRADOR", estados, etapas, transiciones)
