"""Reglas puras de titulación (T087–T091; FR-011, FR-013, FR-014, FR-018, FR-019)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from modulos.compartido.dominio.errores import (
    Conflicto,
    ReglaNegocioViolada,
    TransicionNoPermitida,
)
from modulos.titulacion.infraestructura.registro import definicion_titulacion
from modulos.titulacion.proyecto.dominio.maquina import maquina_proyecto
from modulos.titulacion.proyecto.dominio.reglas import (
    DocenteVerificado,
    presidente_sugerido,
    puede_ser_asesor,
    validar_integrantes,
    validar_jurado,
)
from modulos.titulacion.sustentacion.dominio import calificacion as cal


def docente(condicion: str = "NOMBRADO", categoria: str = "AUXILIAR", anios: int = 5,
            activo: bool = True) -> DocenteVerificado:
    return DocenteVerificado(uuid4(), "60000000", "Docente", condicion, categoria, anios, activo)


@pytest.mark.parametrize(("notas", "final", "resultado"), [
    ((15, 16, 16), 16, "APROBADO"),
    ((16, 17, 17), 17, "APROBADO_MENCION_HONROSA"),
    ((10, 11, 11), 11, "APROBADO"),
    ((10, 10, 11), 10, "DESAPROBADO"),
    ((20, 20, 20), 20, "APROBADO_EXCELENCIA"),
    ((19, 19, 20), 19, "APROBADO_MENCION_HONROSA"),
])
def test_nota_final_y_resultado(notas: tuple[int, ...], final: int, resultado: str) -> None:
    assert cal.nota_final(notas) == final
    assert cal.resultado(final) == resultado


def test_estado_tras_calificar() -> None:
    assert cal.estado_tras_calificar("APROBADO", False, 1) == "APROBADO"
    assert cal.estado_tras_calificar("APROBADO", True, 1) == "APROBADO_CON_OBSERVACIONES"
    assert cal.estado_tras_calificar("DESAPROBADO", False, 1) == "DESAPROBADO"
    assert cal.estado_tras_calificar("DESAPROBADO", False, 2) == "REQUIERE_NUEVO_PROYECTO"
    with pytest.raises(ReglaNegocioViolada):
        cal.validar_nota(21)


def test_advertencias_de_programacion() -> None:
    ahora = datetime(2027, 1, 4, 9)
    avisos = cal.advertencias_programacion(ahora + timedelta(hours=20), ahora,
                                           ahora + timedelta(days=9))
    assert len(avisos) == 2
    assert cal.advertencias_programacion(ahora + timedelta(days=15), ahora,
                                         ahora + timedelta(days=9)) == []


def test_integrantes() -> None:
    validar_integrantes(1, False)
    validar_integrantes(2, True)
    with pytest.raises(ReglaNegocioViolada) as error:
        validar_integrantes(2, False)
    assert error.value.codigo == "TESIS_GRUPAL_NO_PERMITIDA"
    with pytest.raises(ReglaNegocioViolada) as error:
        validar_integrantes(3, True)
    assert error.value.codigo == "MAXIMO_INTEGRANTES"


def test_perfil_de_asesor() -> None:
    assert puede_ser_asesor(docente("NOMBRADO", anios=0))
    assert puede_ser_asesor(docente("CONTRATADO", anios=2))
    assert not puede_ser_asesor(docente("CONTRATADO", anios=1))
    assert not puede_ser_asesor(docente("NOMBRADO", activo=False))


def test_jurado_y_presidente_sugerido() -> None:
    asesor = docente(categoria="ASOCIADO", anios=10)
    principal = docente(categoria="PRINCIPAL", anios=3)
    auxiliar = docente(categoria="AUXILIAR", anios=30)
    assert presidente_sugerido([asesor, principal, auxiliar]) == principal
    validar_jurado([asesor, principal, auxiliar], principal.usuario_id, asesor.usuario_id, "")
    with pytest.raises(ReglaNegocioViolada) as error:
        validar_jurado([principal, auxiliar, docente()], principal.usuario_id,
                       asesor.usuario_id, "")
    assert error.value.codigo == "ASESOR_FUERA_DEL_JURADO"
    with pytest.raises(ReglaNegocioViolada) as error:
        validar_jurado([asesor, principal], principal.usuario_id, asesor.usuario_id, "")
    assert error.value.codigo == "JURADO_INCOMPLETO"
    contratado = docente("CONTRATADO", anios=4)
    with pytest.raises(ReglaNegocioViolada) as error:
        validar_jurado([asesor, principal, contratado], principal.usuario_id,
                       asesor.usuario_id, "")
    assert error.value.codigo == "JUSTIFICACION_CONTRATADOS_REQUERIDA"
    validar_jurado([asesor, principal, contratado], principal.usuario_id, asesor.usuario_id,
                   "Especialista en la línea de investigación.")


def test_maquina_del_proyecto_limita_las_rondas_y_no_calcula_el_dictamen() -> None:
    maquina = maquina_proyecto()
    assert maquina.validar_ronda(1) == 2
    with pytest.raises(TransicionNoPermitida):
        maquina.validar_ronda(2)
    regla = maquina.etapas["PROY_REVISION"].plazo
    assert regla is not None and regla.parametro is None  # aspecto 3: sin vencimiento


def test_la_definicion_se_construye_con_sus_cuatro_subprocesos() -> None:
    definicion = definicion_titulacion()
    assert set(definicion.subprocesos) == {"PROYECTO", "EJECUCION", "SUSTENTACION",
                                           "TRAMITE_TITULO"}
    sustentacion = definicion.subprocesos["SUSTENTACION"]
    # Las transiciones del resultado no se ofrecen a ningún rol como acción genérica.
    assert not [t for t in sustentacion.disponibles("SUSTENTACION_PROGRAMADA", "JURADO")]


def test_calificacion_solo_desde_la_fecha_y_hora_programadas() -> None:
    """Art. 39–41: el jurado califica después del acto público; antes, 409."""
    programada = datetime(2027, 1, 4, 10, 0, tzinfo=cal.LIMA)
    assert not cal.calificacion_habilitada(programada, programada - timedelta(seconds=1))
    assert cal.calificacion_habilitada(programada, programada)
    assert cal.calificacion_habilitada(programada, programada + timedelta(hours=2))
    with pytest.raises(Conflicto) as error:
        cal.exigir_sustentacion_realizada(programada, programada - timedelta(minutes=1))
    assert error.value.codigo == "SUSTENTACION_NO_REALIZADA"
    assert "04/01/2027 a las 10:00 (hora de Lima)" in str(error.value)
    cal.exigir_sustentacion_realizada(programada, programada)


def test_calificacion_compara_instantes_en_cualquier_zona_horaria() -> None:
    """10:00 en Lima son las 15:00 UTC; el mensaje siempre muestra la hora de Lima."""
    programada_utc = datetime(2027, 1, 4, 15, 0, tzinfo=UTC)
    assert not cal.calificacion_habilitada(
        programada_utc, datetime(2027, 1, 4, 9, 59, tzinfo=cal.LIMA)
    )
    assert cal.calificacion_habilitada(programada_utc, datetime(2027, 1, 4, 10, 0, tzinfo=cal.LIMA))
    with pytest.raises(Conflicto, match="a las 10:00 \\(hora de Lima\\)"):
        cal.exigir_sustentacion_realizada(programada_utc, datetime(2027, 1, 4, 14, 0, tzinfo=UTC))
