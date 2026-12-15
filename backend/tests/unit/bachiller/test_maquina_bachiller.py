"""Máquina de estados de bachiller (T058; data-model §5.1; Art. 10–12)."""

import pytest

from modulos.bachiller.dominio.procedimiento import (
    ACTO_FACULTAD,
    ACUERDO_CU,
    CONFORMIDAD,
    DICTAMEN,
    maquina_bachiller,
)
from modulos.bachiller.infraestructura.registro import definicion_bachiller
from modulos.expedientes.dominio.maquina_estados import EventoInicioPlazo, TipoTransicion

M = maquina_bachiller()


@pytest.mark.parametrize(
    ("accion", "origen", "destino", "roles"),
    [
        ("ENVIAR", "BORRADOR", "PENDIENTE_RECEPCION_FISICA", {"ESTUDIANTE"}),
        ("RECIBIR", "PENDIENTE_RECEPCION_FISICA", "EN_ESCUELA", {"MESA_PARTES"}),
        ("DERIVAR_COMISION", "EN_ESCUELA", "EN_COMISION", {"DIRECTOR_ESCUELA"}),
        ("OBSERVAR", "EN_COMISION", "OBSERVADO", {"COMISION_DICTAMINADORA"}),
        ("SUBSANAR", "OBSERVADO", "EN_COMISION", {"ESTUDIANTE"}),
        ("ELEVAR_DECANATO", "DICTAMINADO", "EN_FACULTAD", {"DIRECTOR_ESCUELA"}),
        ("OBSERVAR_UNIDAD", "EN_UNIDAD_CGT", "OBSERVADO_UNIDAD", {"UNIDAD_CGT"}),
        ("SUBSANAR_UNIDAD", "OBSERVADO_UNIDAD", "EN_UNIDAD_CGT", {"ESTUDIANTE"}),
    ],
)
def test_transiciones_con_su_rol(accion: str, origen: str, destino: str, roles: set[str]) -> None:
    transicion = next(t for t in M.transiciones if t.accion == accion)
    assert (transicion.origen, transicion.destino, set(transicion.roles)) == (
        origen,
        destino,
        roles,
    )


@pytest.mark.parametrize(
    ("origen", "tipo", "destinos"),
    [
        ("EN_COMISION", DICTAMEN, {"DICTAMINADO"}),
        ("EN_FACULTAD", ACTO_FACULTAD, {"EN_UNIDAD_CGT"}),
        ("EN_UNIDAD_CGT", CONFORMIDAD, {"EN_CONSEJO_UNIVERSITARIO"}),
        ("EN_CONSEJO_UNIVERSITARIO", ACUERDO_CU, {"GRADO_CONFERIDO", "DENEGADO"}),
    ],
)
def test_solo_una_decision_registrada_produce_estos_estados(
    origen: str, tipo: str, destinos: set[str]
) -> None:
    hacia = [t for t in M.transiciones if t.origen == origen and t.destino in destinos]
    assert hacia and all(
        t.tipo is TipoTransicion.DECISION and t.tipo_decision == tipo and t.origen == origen
        for t in hacia
    )


def test_acuerdo_del_consejo_por_resultado() -> None:
    por_resultado = {
        t.resultado: t.destino for t in M.transiciones if t.tipo_decision == ACUERDO_CU
    }
    assert por_resultado == {"FAVORABLE": "GRADO_CONFERIDO", "DESFAVORABLE": "DENEGADO"}


def test_estados_finales_y_recepcion_fisica() -> None:
    assert {c for c, e in M.estados.items() if e.final} == {"GRADO_CONFERIDO", "DENEGADO"}
    assert M.estados["PENDIENTE_RECEPCION_FISICA"].tramite_recepcion == "SOLICITUD_BACHILLER"


def test_plazos_art_11_y_12() -> None:
    escuela = M.etapas["BAC_ESCUELA"].plazo
    comision = M.etapas["BAC_COMISION"].plazo
    facultad = M.etapas["BAC_FACULTAD"].plazo
    # Art. 11: el evento de inicio del plazo de la Escuela no está determinado; no se calcula.
    assert escuela is not None and escuela.evento_inicio is EventoInicioPlazo.SIN_EVENTO
    # Art. 11: cinco días desde que la Comisión recibe el expediente (la derivación).
    assert comision is not None and comision.evento_inicio is EventoInicioPlazo.TRANSICION
    assert comision.parametro == "BAC_COMISION"
    # Art. 12: siete días hábiles desde la recepción del dictamen (al tramitarse al Decanato).
    assert facultad is not None and facultad.evento_inicio is EventoInicioPlazo.TRANSICION
    assert facultad.parametro == "BAC_FACULTAD"


@pytest.mark.parametrize(
    ("origen", "tipo"),
    [("EN_COMISION", DICTAMEN), ("EN_FACULTAD", ACTO_FACULTAD), ("EN_UNIDAD_CGT", CONFORMIDAD)],
)
def test_solo_una_decision_favorable_hace_avanzar(origen: str, tipo: str) -> None:
    assert M.transicion_por_decision(origen, tipo, "FAVORABLE") is not None
    # Desfavorable: se registra, pero los Art. 11–12 no dicen qué sigue; el estado no cambia.
    assert M.transicion_por_decision(origen, tipo, "DESFAVORABLE") is None


def test_la_conformidad_de_la_unidad_no_otorga_el_grado() -> None:
    conformidad = M.transicion_por_decision("EN_UNIDAD_CGT", CONFORMIDAD, "FAVORABLE")
    assert conformidad is not None and conformidad.destino == "EN_CONSEJO_UNIVERSITARIO"
    otorgan = {t.tipo_decision for t in M.transiciones if t.destino == "GRADO_CONFERIDO"}
    assert otorgan == {ACUERDO_CU}


def test_la_definicion_inscribe_el_vocabulario_y_quien_registra_cada_decision() -> None:
    definicion = definicion_bachiller()
    roles = {d.tipo: set(d.roles) for d in definicion.decisiones}
    assert roles == {
        DICTAMEN: {"COMISION_DICTAMINADORA"},
        ACTO_FACULTAD: {"DECANO", "PERSONAL_ADMINISTRATIVO"},
        CONFORMIDAD: {"UNIDAD_CGT"},
        ACUERDO_CU: {"UNIDAD_CGT"},
    }
