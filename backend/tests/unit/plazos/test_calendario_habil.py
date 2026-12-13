"""CalendarioHabil (T014; research R6; FR-023; SC-004; quickstart V14). Sin base de datos.

Los días no laborables de estas pruebas son ficticios: se pasan explícitamente al calendario.
Calendario de referencia (2027): el 1 de marzo es lunes.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from modulos.compartido.dominio.errores import ReglaNegocioViolada
from modulos.plazos.dominio.calendario import CalendarioHabil, UnidadPlazo

LIMA = ZoneInfo("America/Lima")
FERIADO_FICTICIO = date(2027, 3, 17)  # miércoles


def a_las(dia: date, hora: int = 10, minuto: int = 0) -> datetime:
    return datetime(dia.year, dia.month, dia.day, hora, minuto, tzinfo=LIMA)


def fin_del_dia(dia: date) -> datetime:
    return datetime(dia.year, dia.month, dia.day, 23, 59, 59, tzinfo=LIMA)


# --- Días hábiles ------------------------------------------------------------------------------

def test_sabados_domingos_y_dias_no_laborables_no_son_habiles() -> None:
    calendario = CalendarioHabil([FERIADO_FICTICIO])
    assert calendario.es_habil(date(2027, 3, 12))  # viernes
    assert not calendario.es_habil(date(2027, 3, 13))  # sábado
    assert not calendario.es_habil(date(2027, 3, 14))  # domingo
    assert not calendario.es_habil(FERIADO_FICTICIO)
    assert calendario.es_habil(date(2027, 3, 18))


def test_el_vencimiento_es_el_n_esimo_dia_habil_posterior_al_evento() -> None:
    calendario = CalendarioHabil([])
    # Evento el lunes 8: el día del evento no cuenta; el 1.er día hábil es el martes 9.
    assert calendario.sumar_dias_habiles(date(2027, 3, 8), 1) == date(2027, 3, 9)
    # 5 días hábiles desde el lunes 8: 9, 10, 11, 12 y 15 (salta el fin de semana).
    assert calendario.sumar_dias_habiles(date(2027, 3, 8), 5) == date(2027, 3, 15)


def test_evento_en_dia_no_habil() -> None:
    """Un evento en sábado: el 1.er día hábil posterior es el lunes."""
    calendario = CalendarioHabil([])
    assert calendario.sumar_dias_habiles(date(2027, 3, 13), 1) == date(2027, 3, 15)


def test_quince_dias_habiles_que_cruzan_un_feriado_coinciden_con_el_calculo_manual() -> None:
    """SC-004 / V14. Cálculo manual desde el lunes 8 de marzo de 2027, con feriado el 17:
    9(1) 10(2) 11(3) 12(4) | 15(5) 16(6) [17 feriado] 18(7) 19(8) | 22(9) 23(10) 24(11) 25(12)
    26(13) | 29(14) 30(15) → martes 30 de marzo. Sin el feriado sería el lunes 29."""
    con_feriado = CalendarioHabil([FERIADO_FICTICIO])
    sin_feriado = CalendarioHabil([])
    evento = a_las(date(2027, 3, 8), 16, 45)

    vence = con_feriado.vencimiento(evento, 15, UnidadPlazo.DIAS_HABILES)
    assert vence.fecha_hora == fin_del_dia(date(2027, 3, 30))
    assert vence.pendiente_validacion is False
    assert sin_feriado.vencimiento(evento, 15, "DIAS_HABILES").fecha_hora == fin_del_dia(
        date(2027, 3, 29)
    )


def test_varios_dias_no_laborables_seguidos() -> None:
    # Jueves 1 y viernes 2 de abril de 2027 no laborables (ficticios): de miércoles 31 de marzo,
    # 1 día hábil → lunes 5 de abril.
    calendario = CalendarioHabil([date(2027, 4, 1), date(2027, 4, 2)])
    assert calendario.sumar_dias_habiles(date(2027, 3, 31), 1) == date(2027, 4, 5)


def test_el_vencimiento_es_a_las_23_59_59_hora_de_lima() -> None:
    calendario = CalendarioHabil([])
    vence = calendario.vencimiento(a_las(date(2027, 3, 8)), 5, UnidadPlazo.DIAS_HABILES)
    assert vence.fecha_hora == datetime(2027, 3, 15, 23, 59, 59, tzinfo=LIMA)
    assert vence.fecha_hora.utcoffset() == timedelta(hours=-5)


def test_el_dia_del_evento_se_toma_en_hora_de_lima() -> None:
    """Las 02:00 UTC del martes 9 son las 21:00 del lunes 8 en Lima: el evento es del lunes."""
    calendario = CalendarioHabil([])
    evento_utc = datetime(2027, 3, 9, 2, 0, tzinfo=ZoneInfo("UTC"))
    vence = calendario.vencimiento(evento_utc, 1, UnidadPlazo.DIAS_HABILES)
    assert vence.fecha_hora == fin_del_dia(date(2027, 3, 9))


# --- Horas ----------------------------------------------------------------------------------

def test_horas_corridas_y_marcadas_como_pendientes_de_validacion() -> None:
    """48 horas (Art. 35 y 37) se cuentan corridas, incluido el fin de semana y los feriados;
    la unidad está pendiente de validación (spec, aspecto 8)."""
    calendario = CalendarioHabil([date(2027, 3, 13)])
    evento = a_las(date(2027, 3, 12), 15, 30)  # viernes
    vence = calendario.vencimiento(evento, 48, UnidadPlazo.HORAS)
    assert vence.fecha_hora == a_las(date(2027, 3, 14), 15, 30)  # domingo, misma hora
    assert vence.pendiente_validacion is True
    assert vence.aviso and "aspecto 8" in vence.aviso


# --- Errores controlados -------------------------------------------------------------------

def test_meses_no_se_calcula_y_devuelve_un_error_explicito() -> None:
    calendario = CalendarioHabil([])
    with pytest.raises(ReglaNegocioViolada) as error:
        calendario.vencimiento(a_las(date(2027, 3, 8)), 6, UnidadPlazo.MESES)
    assert error.value.codigo == "UNIDAD_PLAZO_NO_SOPORTADA"
    with pytest.raises(ReglaNegocioViolada, match="MESES"):
        calendario.vencimiento(a_las(date(2027, 3, 8)), 6, "MESES")


def test_unidad_desconocida() -> None:
    with pytest.raises(ReglaNegocioViolada) as error:
        CalendarioHabil([]).vencimiento(a_las(date(2027, 3, 8)), 2, "SEMANAS")
    assert error.value.codigo == "UNIDAD_PLAZO_NO_SOPORTADA"


@pytest.mark.parametrize("cantidad", [0, -1])
def test_cantidad_no_positiva(cantidad: int) -> None:
    with pytest.raises(ReglaNegocioViolada) as error:
        CalendarioHabil([]).vencimiento(a_las(date(2027, 3, 8)), cantidad, "DIAS_HABILES")
    assert error.value.codigo == "CANTIDAD_PLAZO_INVALIDA"
    with pytest.raises(ReglaNegocioViolada):
        CalendarioHabil([]).sumar_dias_habiles(date(2027, 3, 8), cantidad)


def test_fecha_hora_sin_zona_horaria_se_rechaza() -> None:
    with pytest.raises(ValueError, match="zona horaria"):
        CalendarioHabil([]).vencimiento(datetime(2027, 3, 8, 10), 1, "DIAS_HABILES")


def test_el_calendario_no_depende_del_orden_ni_de_duplicados() -> None:
    a = CalendarioHabil([FERIADO_FICTICIO, date(2027, 3, 16), FERIADO_FICTICIO])
    b = CalendarioHabil([date(2027, 3, 16), FERIADO_FICTICIO])
    assert a.sumar_dias_habiles(date(2027, 3, 15), 2) == b.sumar_dias_habiles(
        date(2027, 3, 15), 2
    ) == date(2027, 3, 19)
