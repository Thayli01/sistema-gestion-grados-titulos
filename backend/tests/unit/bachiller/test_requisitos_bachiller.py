"""Requisitos de bachiller (T059; FR-009; Art. 9–10 del RCU N.° 3403-2024-UNSCH-CU). Python puro."""

import pytest

from modulos.bachiller.dominio.requisitos import (
    CODIGO_IDIOMA,
    DATO,
    GENERALES,
    VERIFICACION_EXTERNA,
    requisitos_de_programa,
)


def test_los_literales_a_h_del_art_10_aplican_a_todo_programa() -> None:
    assert [r.literal for r in GENERALES] == ["a)", "b)", "c)", "d)", "e)", "f)", "g)", "h)"]
    assert all(r.articulo.startswith("Art. 10 ") for r in GENERALES)
    assert all("pendiente" not in r.descripcion for r in GENERALES)
    assert "Director de la Escuela Profesional" in GENERALES[0].descripcion


def test_tipo_de_cada_requisito_segun_su_literal() -> None:
    tipos = {r.literal: r.tipo_dato for r in GENERALES}
    assert tipos["b)"] == VERIFICACION_EXTERNA  # recibo de pago (servicio de pagos)
    assert tipos["c)"] == DATO and tipos["d)"] == DATO  # se consignan
    assert {tipos[x] for x in ("a)", "e)", "f)", "g)", "h)")} <= {"ARCHIVO_PDF", "ARCHIVO_IMAGEN"}


def test_idioma_solo_para_programas_que_no_cursaron_las_asignaturas() -> None:
    # Art. 9: el programa lo cursó en su plan (acta de evaluación final): sin literal i).
    con_idioma = requisitos_de_programa(True)
    assert CODIGO_IDIOMA not in {r.codigo for r in con_idioma}
    # Art. 10 i): certificación del INDI, con los idiomas que fija el reglamento del programa.
    sin_idioma = requisitos_de_programa(False, "inglés o lengua nativa")
    idioma = sin_idioma[-1]
    assert (idioma.codigo, idioma.literal) == (CODIGO_IDIOMA, "i)")
    assert "INDI" in idioma.descripcion and "inglés o lengua nativa" in idioma.descripcion
    assert len(sin_idioma) == 9


def test_el_programa_debe_indicar_su_idioma() -> None:
    with pytest.raises(ValueError, match="idiomas"):
        requisitos_de_programa(False, "  ")


def test_ningun_requisito_exige_duracion_de_estudios() -> None:
    # No se bloquea por duración de estudios (Disposición Final Cuarta): ningún requisito la pide.
    textos = " ".join(r.descripcion.lower() for r in requisitos_de_programa(False, "inglés"))
    assert "duración" not in textos and "años de estudio" not in textos
