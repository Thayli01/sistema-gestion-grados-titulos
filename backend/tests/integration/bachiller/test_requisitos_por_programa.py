"""Requisitos de bachiller por programa de estudios en el catálogo (T059; Art. 1, 9 y 10 i).

La certificación del INDI se exige solo al programa configurado sin asignaturas de idioma; la
solicitud se congela con los requisitos de su escuela. Requiere PostgreSQL.
"""

from typing import Any

import pytest

from demo.datos_bachiller import crear_requisitos
from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad, TipoRequisito
from modulos.expedientes.infraestructura.repositorios import LectorParametrosCatalogos

pytestmark = pytest.mark.django_db


@pytest.fixture
def escuelas(db: Any) -> tuple[EscuelaProfesional, EscuelaProfesional]:
    facultad = Facultad.objects.create(codigo="FIC", nombre="Facultad Ficticia")
    con = EscuelaProfesional.objects.create(facultad=facultad, codigo="ECI", nombre="Con idiomas")
    sin = EscuelaProfesional.objects.create(facultad=facultad, codigo="ESI", nombre="Sin idiomas")
    crear_requisitos([(con, True, ""), (sin, False, "quechua")])
    return con, sin


def codigos(escuela: EscuelaProfesional) -> set[str]:
    return {r["codigo"] for r in LectorParametrosCatalogos().requisitos("BACHILLER", escuela.pk)}


def test_el_idioma_depende_del_programa(
    escuelas: tuple[EscuelaProfesional, EscuelaProfesional],
) -> None:
    con, sin = escuelas
    assert "BAC_IDIOMA_INDI" not in codigos(con)
    assert "BAC_IDIOMA_INDI" in codigos(sin)
    assert len(codigos(con)) == 8 and len(codigos(sin)) == 9
    idioma = TipoRequisito.objects.get(codigo="BAC_IDIOMA_INDI")
    assert idioma.escuela == sin and "quechua" in idioma.descripcion


def test_recargar_reemplaza_textos_provisionales_sin_borrarlos(
    escuelas: tuple[EscuelaProfesional, EscuelaProfesional],
) -> None:
    con, _ = escuelas
    provisional = TipoRequisito.objects.create(
        procedimiento="BACHILLER",
        codigo="BAC_REQ_A",
        descripcion="pendiente",
        articulo="x",
        tipo_dato="ARCHIVO_PDF",
    )
    crear_requisitos([(con, True, "")])
    provisional.refresh_from_db()
    assert provisional.vigente is False
    assert "BAC_REQ_A" not in codigos(con)
