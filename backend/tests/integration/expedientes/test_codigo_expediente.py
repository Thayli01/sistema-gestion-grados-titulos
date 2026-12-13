"""Numeración de expedientes (T169; data-model §3, `ContadorExpediente`; research R19)."""

import threading
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.db import IntegrityError, connection, transaction

from modulos.expedientes.aplicacion.puertos import ExpedienteDatos
from modulos.expedientes.infraestructura.modelos import Expediente
from modulos.expedientes.infraestructura.repositorios import GeneradorCodigoOrm
from tests.apoyo_expedientes import PROC_SIMPLE, PROC_SUB, RelojFijo

pytestmark = pytest.mark.django_db(transaction=True)

N = 8


def test_creaciones_simultaneas_obtienen_codigos_distintos_y_consecutivos(
    crear_expediente: Callable[..., ExpedienteDatos],
) -> None:
    barrera, codigos, errores = threading.Barrier(N), [], []

    def crear() -> None:
        try:
            barrera.wait()
            codigos.append(crear_expediente(PROC_SIMPLE).codigo)
        except Exception as error:  # noqa: BLE001
            errores.append(error)
        finally:
            connection.close()

    hilos = [threading.Thread(target=crear) for _ in range(N)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()
    assert errores == []
    anio = datetime.now(ZoneInfo("America/Lima")).year
    assert sorted(codigos) == [f"BAC-{anio}-{n:06d}" for n in range(1, N + 1)]


def test_cada_procedimiento_tiene_su_correlativo(
    crear_expediente: Callable[..., ExpedienteDatos],
) -> None:
    primero = crear_expediente(PROC_SIMPLE).codigo
    segundo = crear_expediente(PROC_SIMPLE).codigo
    titulacion = crear_expediente(PROC_SUB).codigo
    assert primero.startswith("BAC-") and primero.endswith("-000001")
    assert segundo.endswith("-000002")
    assert titulacion.startswith("TIT-") and titulacion.endswith("-000001")


def test_al_cambiar_el_anio_la_numeracion_empieza_en_1(db: Any) -> None:
    with transaction.atomic():
        diciembre = GeneradorCodigoOrm(RelojFijo(datetime(2026, 12, 31, 12, tzinfo=UTC)))
        assert diciembre.generar(PROC_SIMPLE) == "BAC-2026-000001"
        assert diciembre.generar(PROC_SIMPLE) == "BAC-2026-000002"
        # 2027-01-01 03:00 UTC es todavía 2026-12-31 en Lima: el año es el de Lima.
        aun_2026 = GeneradorCodigoOrm(RelojFijo(datetime(2027, 1, 1, 3, tzinfo=UTC)))
        assert aun_2026.generar(PROC_SIMPLE) == "BAC-2026-000003"
        enero = GeneradorCodigoOrm(RelojFijo(datetime(2027, 1, 1, 12, tzinfo=UTC)))
        assert enero.generar(PROC_SIMPLE) == "BAC-2027-000001"


def test_una_creacion_que_se_deshace_no_consume_numero(db: Any) -> None:
    generador = GeneradorCodigoOrm(RelojFijo(datetime(2026, 6, 1, 12, tzinfo=UTC)))
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            assert generador.generar(PROC_SIMPLE) == "BAC-2026-000001"
            raise RuntimeError("se deshace")
    with transaction.atomic():
        assert generador.generar(PROC_SIMPLE) == "BAC-2026-000001"


def test_el_codigo_solo_se_genera_dentro_de_una_transaccion(db: Any) -> None:
    with pytest.raises(RuntimeError):
        GeneradorCodigoOrm(RelojFijo(datetime(2026, 6, 1, tzinfo=UTC))).generar(PROC_SIMPLE)


def test_la_base_rechaza_un_codigo_duplicado(
    crear_expediente: Callable[..., ExpedienteDatos],
) -> None:
    existente = Expediente.objects.get(pk=crear_expediente(PROC_SIMPLE).id)
    with pytest.raises(IntegrityError), transaction.atomic():
        Expediente.objects.create(
            codigo=existente.codigo, procedimiento=PROC_SIMPLE, escuela=existente.escuela,
            estado="BORRADOR",
        )
