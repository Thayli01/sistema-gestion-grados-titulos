"""Motor genérico de máquinas de estado (T020; FR-008; research R5; data-model §3, "Estados de
la máquina y etapas"). Sin base de datos, con una máquina de prueba."""

from datetime import UTC, datetime, timedelta

import pytest

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    ReglaNegocioViolada,
    TransicionNoPermitida,
)
from modulos.expedientes.dominio.avisos_normativos import AVISOS, avisos_para
from modulos.expedientes.dominio.etapa import EstadoEtapa, esta_vencida
from modulos.expedientes.dominio.maquina_estados import (
    DefinicionEtapa,
    DefinicionInvalida,
    Estado,
    EventoInicioPlazo,
    MaquinaEstados,
    ReglaPlazo,
    TipoTransicion,
    Transicion,
)
from tests.apoyo_expedientes import COMISION, DIRECTOR, ESTUDIANTE, MESA, maquina_prueba


@pytest.fixture
def maquina() -> MaquinaEstados:
    return maquina_prueba()


# --- Transiciones ---------------------------------------------------------------------------------

def test_rechaza_transiciones_no_definidas(maquina: MaquinaEstados) -> None:
    with pytest.raises(TransicionNoPermitida) as error:
        maquina.ejecutar("BORRADOR", "DERIVAR", DIRECTOR)
    assert error.value.codigo == "TRANSICION_NO_PERMITIDA"


def test_rechaza_un_rol_no_autorizado_por_la_maquina(maquina: MaquinaEstados) -> None:
    with pytest.raises(AccesoDenegado):
        maquina.ejecutar("EN_REVISION", "DERIVAR", ESTUDIANTE)
    assert maquina.ejecutar("EN_REVISION", "DERIVAR", DIRECTOR).destino == "EN_COMISION"


def test_rechaza_transiciones_bloqueadas_sin_decision(maquina: MaquinaEstados) -> None:
    """FR-008: una transición 🔒 solo ocurre al registrar una Decision con su documento."""
    with pytest.raises(TransicionNoPermitida) as error:
        maquina.ejecutar("EN_COMISION", "DICTAMINAR_FAV", COMISION)
    assert "decisión" in error.value.mensaje


def test_la_ruta_de_transiciones_no_ejecuta_envio_recepcion_ni_observacion(
    maquina: MaquinaEstados,
) -> None:
    with pytest.raises(TransicionNoPermitida):
        maquina.ejecutar("BORRADOR", "ENVIAR", ESTUDIANTE)
    with pytest.raises(TransicionNoPermitida):
        maquina.ejecutar("PENDIENTE_RECEPCION", "RECIBIR", MESA)


def test_decision_produce_la_transicion_de_su_resultado(maquina: MaquinaEstados) -> None:
    favorable = maquina.transicion_por_decision("EN_COMISION", "DICTAMEN_PRUEBA", "FAVORABLE")
    desfavorable = maquina.transicion_por_decision(
        "EN_COMISION", "DICTAMEN_PRUEBA", "DESFAVORABLE"
    )
    assert favorable is not None and favorable.destino == "APROBADO"
    assert desfavorable is not None and desfavorable.destino == "DENEGADO"
    assert maquina.transicion_por_decision("EN_REVISION", "DICTAMEN_PRUEBA", "FAVORABLE") is None


def test_subsanacion_con_observaciones_pendientes(maquina: MaquinaEstados) -> None:
    with pytest.raises(Conflicto) as error:
        maquina.ejecutar("OBSERVADO", "SUBSANAR", ESTUDIANTE, observaciones_pendientes=1)
    assert error.value.codigo == "OBSERVACIONES_PENDIENTES"
    assert maquina.ejecutar("OBSERVADO", "SUBSANAR", ESTUDIANTE).destino == "EN_REVISION"


def test_maximo_de_rondas_de_observacion(maquina: MaquinaEstados) -> None:
    assert maquina.validar_ronda(0) == 1
    assert maquina.validar_ronda(1) == 2
    with pytest.raises(TransicionNoPermitida) as error:
        maquina.validar_ronda(2)
    assert error.value.codigo == "MAXIMO_RONDAS_OBSERVACION"
    assert maquina_prueba(max_rondas=None).validar_ronda(10) == 11


def test_estado_no_inscrito(maquina: MaquinaEstados) -> None:
    with pytest.raises(ReglaNegocioViolada) as error:
        maquina.transicion("INVENTADO", "DERIVAR")
    assert error.value.codigo == "ESTADO_NO_REGISTRADO"


def test_acciones_disponibles_por_rol(maquina: MaquinaEstados) -> None:
    assert [t.accion for t in maquina.disponibles("EN_REVISION", DIRECTOR)] == [
        "OBSERVAR", "DERIVAR",
    ]
    assert maquina.disponibles("EN_COMISION", COMISION) == []  # solo 🔒: van por decisiones


def test_tramite_de_cada_estado_pendiente_de_recepcion(maquina: MaquinaEstados) -> None:
    assert maquina.tramite_pendiente("PENDIENTE_RECEPCION") == "TRAMITE_PRUEBA"
    assert maquina.tramite_pendiente("EN_REVISION") is None
    assert maquina.estados_pendientes_de_recepcion() == {"PENDIENTE_RECEPCION"}


# --- Etapas ---------------------------------------------------------------------------------------

def test_otra_etapa_completa_la_anterior_y_crea_la_nueva(maquina: MaquinaEstados) -> None:
    cambio = maquina.planificar(maquina.transicion("EN_REVISION", "DERIVAR"))
    assert cambio.completar_actual and not cambio.final
    assert cambio.nueva is not None and cambio.nueva.codigo == "E_COMISION"
    assert cambio.estado_etapa is EstadoEtapa.EN_CURSO and cambio.recalcular_plazo


def test_estados_que_comparten_etapa_la_mantienen(maquina: MaquinaEstados) -> None:
    observar = maquina.planificar(maquina.transicion("EN_REVISION", "OBSERVAR"))
    assert not observar.completar_actual and observar.nueva is None
    assert observar.estado_etapa is EstadoEtapa.OBSERVADA
    assert not observar.recalcular_plazo  # la transición no declara que reinicia el plazo
    subsanar = maquina.planificar(maquina.transicion("OBSERVADO", "SUBSANAR"))
    assert subsanar.estado_etapa is EstadoEtapa.EN_CURSO and subsanar.nueva is None


def test_reiniciar_el_plazo_lo_declara_la_transicion() -> None:
    base = maquina_prueba()
    transiciones = [
        Transicion(t.accion, t.origen, t.destino, t.roles, t.tipo, t.tipo_decision, t.resultado,
                   reinicia_plazo=t.accion == "SUBSANAR", parametro_plazo=t.parametro_plazo)
        for t in base.transiciones
    ]
    maquina = MaquinaEstados("REINICIA", "BORRADOR", base.estados.values(),
                             base.etapas.values(), transiciones, 2)
    assert maquina.planificar(maquina.transicion("OBSERVADO", "SUBSANAR")).recalcular_plazo


def test_estado_final_completa_la_etapa_sin_crear_otra(maquina: MaquinaEstados) -> None:
    transicion = maquina.transicion_por_decision("EN_COMISION", "DICTAMEN_PRUEBA", "FAVORABLE")
    assert transicion is not None
    cambio = maquina.planificar(transicion)
    assert cambio.final and cambio.completar_actual and cambio.nueva is None
    assert maquina.es_final("APROBADO") and maquina.etapa_de("APROBADO") is None


def test_cada_estado_no_final_tiene_su_etapa(maquina: MaquinaEstados) -> None:
    for codigo, estado in maquina.estados.items():
        assert (maquina.etapa_de(codigo) is None) == estado.final


def test_etapa_inicial(maquina: MaquinaEstados) -> None:
    etapa, estado = maquina.etapa_inicial()
    assert etapa.codigo == "E_PRESENTACION" and estado is EstadoEtapa.EN_CURSO


# --- Validación de la definición (al arrancar) ----------------------------------------------------

ETAPA = DefinicionEtapa("E", "Etapa", DIRECTOR)


def _maquina(estados: list[Estado], transiciones: list[Transicion]) -> MaquinaEstados:
    return MaquinaEstados("X", "A", estados, [ETAPA], transiciones)


def test_un_estado_no_final_sin_etapa_es_invalido() -> None:
    with pytest.raises(DefinicionInvalida):
        _maquina([Estado("A", "E"), Estado("B")], [])


def test_un_estado_final_no_tiene_etapa() -> None:
    with pytest.raises(DefinicionInvalida):
        _maquina([Estado("A", "E"), Estado("F", "E", final=True)], [])


def test_accion_duplicada_en_el_mismo_estado() -> None:
    a_b = Transicion("IR", "A", "B", frozenset({DIRECTOR}))
    with pytest.raises(DefinicionInvalida):
        _maquina([Estado("A", "E"), Estado("B", "E")], [a_b, a_b])


def test_decision_ambigua_en_el_mismo_estado() -> None:
    estados = [Estado("A", "E"), Estado("B", final=True), Estado("C", final=True)]
    uno = Transicion("D1", "A", "B", tipo=TipoTransicion.DECISION, tipo_decision="T")
    dos = Transicion("D2", "A", "C", tipo=TipoTransicion.DECISION, tipo_decision="T",
                     resultado="FAVORABLE")
    with pytest.raises(DefinicionInvalida):
        _maquina(estados, [uno, dos])


def test_solo_las_bloqueadas_llevan_tipo_de_decision() -> None:
    with pytest.raises(DefinicionInvalida):
        _maquina([Estado("A", "E"), Estado("B", "E")],
                 [Transicion("IR", "A", "B", tipo_decision="T")])


def test_estado_pendiente_de_recepcion_sin_transicion_de_recepcion() -> None:
    with pytest.raises(DefinicionInvalida):
        _maquina([Estado("A", "E", tramite_recepcion="TR"), Estado("B", "E")], [])


def test_la_regla_de_plazo_declara_su_evento_sin_valor_por_defecto() -> None:
    with pytest.raises(TypeError):
        ReglaPlazo()  # type: ignore[call-arg]
    with pytest.raises(DefinicionInvalida):
        ReglaPlazo(EventoInicioPlazo.TRANSICION)  # falta el parámetro
    assert ReglaPlazo(EventoInicioPlazo.SIN_EVENTO).parametro is None


# --- Vencimiento calculado y avisos normativos ----------------------------------------------------

AHORA = datetime(2026, 12, 14, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    ("vence", "estado", "esperado"),
    [
        (AHORA - timedelta(seconds=1), "EN_CURSO", True),
        (AHORA - timedelta(seconds=1), "OBSERVADA", True),
        (AHORA + timedelta(seconds=1), "EN_CURSO", False),
        (AHORA - timedelta(days=3), "COMPLETADA", False),
        (AHORA - timedelta(days=3), "ANULADA", False),
        (None, "EN_CURSO", False),
    ],
)
def test_esta_vencida(vence: datetime | None, estado: str, esperado: bool) -> None:
    assert esta_vencida(vence, estado, AHORA) is esperado


def test_avisos_normativos_son_los_17_aspectos() -> None:
    assert [a.codigo for a in AVISOS] == [f"ASPECTO_{n:02d}" for n in range(1, 18)]
    assert all(a.texto and a.articulos for a in AVISOS)


def test_avisos_por_procedimiento() -> None:
    bachiller = {a.codigo for a in avisos_para("BACHILLER")}
    titulacion = {a.codigo for a in avisos_para("TITULACION_TESIS")}
    assert "ASPECTO_17" in bachiller and "ASPECTO_17" not in titulacion
    assert {"ASPECTO_15", "ASPECTO_16", "ASPECTO_03"} <= titulacion - bachiller
