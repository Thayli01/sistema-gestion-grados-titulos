"""Fecha fijada compartida entre réplicas (T172; T051; research R19). Requiere PostgreSQL."""

from datetime import datetime
from zoneinfo import ZoneInfo

import psycopg
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection

from modulos.compartido.infraestructura.fecha_fijada import obtener_reloj
from modulos.compartido.infraestructura.reloj import RelojSistema

LIMA = ZoneInfo("America/Lima")


def leer_desde_otra_conexion() -> datetime | None:
    """Lee la fila con una conexión independiente, como lo haría otra réplica."""
    datos = connection.settings_dict
    with psycopg.connect(
        host=datos["HOST"], port=datos["PORT"], dbname=datos["NAME"],
        user=datos["USER"], password=datos["PASSWORD"],
    ) as otra, otra.cursor() as cursor:
        cursor.execute("select fecha_hora from compartido_fecha_fijada where id = 1")
        fila = cursor.fetchone()
        return fila[0] if fila else None


@pytest.mark.django_db(transaction=True)
def test_fecha_fijada_es_la_misma_para_otra_conexion(settings) -> None:
    settings.ENTORNO = "desarrollo"
    call_command("fijar_fecha", "2027-03-15")
    esperada = datetime(2027, 3, 15, 12, 0, tzinfo=LIMA)

    assert leer_desde_otra_conexion() == esperada
    connection.close()  # el reloj vuelve a leer con una conexión nueva
    assert obtener_reloj().ahora() == esperada

    call_command("fijar_fecha", "--quitar")
    assert leer_desde_otra_conexion() is None
    assert obtener_reloj().ahora() != esperada


@pytest.mark.django_db
def test_acepta_fecha_y_hora(settings) -> None:
    settings.ENTORNO = "desarrollo"
    call_command("fijar_fecha", "2027-03-15T09:30")
    assert obtener_reloj().ahora() == datetime(2027, 3, 15, 9, 30, tzinfo=LIMA)


@pytest.mark.django_db
def test_rechaza_fecha_invalida(settings) -> None:
    settings.ENTORNO = "desarrollo"
    with pytest.raises(CommandError, match="AAAA-MM-DD"):
        call_command("fijar_fecha", "15/03/2027")


@pytest.mark.django_db
@pytest.mark.parametrize("entorno", ["pruebas", "produccion"])
def test_fuera_de_desarrollo_se_niega_y_usa_la_hora_real(settings, entorno: str) -> None:
    settings.ENTORNO = entorno
    with pytest.raises(CommandError, match="desarrollo"):
        call_command("fijar_fecha", "2027-03-15")
    assert isinstance(obtener_reloj(), RelojSistema)
