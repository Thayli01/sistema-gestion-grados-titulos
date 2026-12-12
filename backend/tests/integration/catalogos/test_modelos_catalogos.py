"""Modelos de catálogos (T029; data-model §2). Requiere PostgreSQL."""

import datetime

import pytest
from django.db import IntegrityError, transaction

from modulos.catalogos.infraestructura.modelos import (
    AlcanceDiaNoLaborable,
    DiaNoLaborable,
    EscuelaProfesional,
    Facultad,
    ParametroPlazo,
    Procedimiento,
    TipoDato,
    TipoRequisito,
    UnidadPlazo,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def escuela() -> EscuelaProfesional:
    facultad = Facultad.objects.create(codigo="FIC", nombre="Facultad Ficticia")
    return EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EF1", nombre="Escuela 1", permite_tesis_grupal=True
    )


def requisito(**campos) -> TipoRequisito:
    datos = {
        "procedimiento": Procedimiento.BACHILLER,
        "codigo": "BAC_RECIBO_PAGO",
        "descripcion": "Recibo de pago",
        "articulo": "Art. 10 b)",
        "tipo_dato": TipoDato.DATO,
    }
    datos.update(campos)
    return TipoRequisito.objects.create(**datos)


def test_escuela_pertenece_a_facultad(escuela: EscuelaProfesional) -> None:
    assert escuela.facultad.escuelas.get() == escuela
    assert escuela.permite_tesis_grupal is True


def test_requisito_general_y_ajuste_por_escuela(escuela: EscuelaProfesional) -> None:
    requisito()
    requisito(escuela=escuela)  # ajuste por escuela del mismo código (Art. 1)
    with pytest.raises(IntegrityError), transaction.atomic():
        requisito()
    with pytest.raises(IntegrityError), transaction.atomic():
        requisito(escuela=escuela)


def test_subproceso_solo_en_titulacion() -> None:
    requisito(
        procedimiento=Procedimiento.TITULACION_TESIS, codigo="PROY_ANEXO", subproceso="PROYECTO"
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        requisito(codigo="BAC_X", subproceso="PROYECTO")


def test_parametro_plazo_unico_y_positivo(escuela: EscuelaProfesional) -> None:
    datos = {"codigo": "BAC_COMISION", "descripcion": "Dictamen", "articulo": "Art. 11",
             "cantidad": 5, "unidad": UnidadPlazo.DIAS_HABILES}
    ParametroPlazo.objects.create(**datos)
    ParametroPlazo.objects.create(**{**datos, "escuela": escuela, "cantidad": 6})
    with pytest.raises(IntegrityError), transaction.atomic():
        ParametroPlazo.objects.create(**datos)
    with pytest.raises(IntegrityError), transaction.atomic():
        ParametroPlazo.objects.create(**{**datos, "codigo": "OTRO", "cantidad": 0})


def test_dia_no_laborable_unico_por_fecha() -> None:
    fecha = datetime.date(2026, 7, 28)
    DiaNoLaborable.objects.create(
        fecha=fecha, descripcion="Fiestas Patrias", alcance=AlcanceDiaNoLaborable.NACIONAL
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        DiaNoLaborable.objects.create(
            fecha=fecha, descripcion="Duplicado", alcance=AlcanceDiaNoLaborable.REGIONAL
        )
