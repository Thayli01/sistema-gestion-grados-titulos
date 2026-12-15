"""Preparación de particiones anuales de la auditoría por el migrador (research R10; alternativa
B aprobada el 2026-12-13). Requiere PostgreSQL.
"""

import datetime
from io import StringIO
from zoneinfo import ZoneInfo

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.utils import timezone

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.auditoria.infraestructura.particiones import (
    Resultado,
    particiones_faltantes,
    preparar_particion,
)
from modulos.compartido.infraestructura.rol_aplicacion import (
    aplicar_privilegios,
    asegurar_rol,
    particiones_sin_trigger_truncate,
)

pytestmark = pytest.mark.django_db
LIMA = ZoneInfo("America/Lima")
ROL_PRUEBA = "particiones_prueba_app"


def ejecutar(sql: str, parametros=None) -> list[tuple]:
    with connection.cursor() as cursor:
        cursor.execute(sql, parametros)
        return cursor.fetchall() if cursor.description else []


def registro(fecha_hora: datetime.datetime) -> RegistroAuditoria:
    return RegistroAuditoria.objects.create(
        rol_activo="ADMINISTRADOR", accion="PRUEBA", entidad="Prueba", entidad_id="1",
        fecha_hora=fecha_hora,
    )


def particion_de(fila: RegistroAuditoria) -> str:
    [(nombre,)] = ejecutar(
        "SELECT tableoid::regclass::text FROM auditoria_registro WHERE id = %s", [fila.id]
    )
    return nombre


def test_crea_la_particion_y_es_idempotente() -> None:
    with connection.cursor() as cursor:
        assert particiones_faltantes(cursor, [2091]) == [2091]
        assert preparar_particion(cursor, 2091).resultado is Resultado.CREADA
        assert preparar_particion(cursor, 2091).resultado is Resultado.EXISTENTE
        assert particiones_faltantes(cursor, [2091]) == []
        assert particiones_sin_trigger_truncate(cursor, "auditoria_registro") == []
    # Límites en hora de Lima.
    assert particion_de(registro(datetime.datetime(2091, 1, 1, 0, 0, tzinfo=LIMA))) == (
        "auditoria_registro_2091"
    )
    assert particion_de(registro(datetime.datetime(2090, 12, 31, 23, 59, tzinfo=LIMA))) == (
        "auditoria_registro_resto"
    )


def test_no_mueve_registros_de_un_anio_que_ya_esta_en_la_particion_por_defecto() -> None:
    fila = registro(datetime.datetime(2092, 6, 1, tzinfo=LIMA))
    with connection.cursor() as cursor:
        estado = preparar_particion(cursor, 2092)
        assert estado.resultado is Resultado.OMITIDA_CON_REGISTROS_POR_DEFECTO
        assert particiones_faltantes(cursor, [2092]) == [2092]
    assert particion_de(fila) == "auditoria_registro_resto"


def test_la_particion_nueva_no_concede_privilegios_y_la_aplicacion_inserta_por_la_tabla() -> None:
    with connection.cursor() as cursor:
        preparar_particion(cursor, 2093)
        asegurar_rol(cursor, ROL_PRUEBA, None)
        aplicar_privilegios(cursor, ROL_PRUEBA)
    assert ejecutar(
        "SELECT has_table_privilege(%s, 'auditoria_registro_2093', "
        "'SELECT,INSERT,UPDATE,DELETE,TRUNCATE')",
        [ROL_PRUEBA],
    ) == [(False,)]
    ejecutar(f'SET LOCAL ROLE "{ROL_PRUEBA}"')
    fila = registro(datetime.datetime(2093, 3, 1, tzinfo=LIMA))
    ejecutar("RESET ROLE")
    assert particion_de(fila) == "auditoria_registro_2093"


def test_el_comando_prepara_el_anio_actual_y_el_siguiente(settings) -> None:
    settings.DB_CONEXION = "propietario"
    actual = timezone.localdate().year
    salida = StringIO()
    call_command("preparar_particiones_auditoria", stdout=salida)
    with connection.cursor() as cursor:
        assert particiones_faltantes(cursor, [actual, actual + 1]) == []
    segunda = StringIO()
    call_command("preparar_particiones_auditoria", stdout=segunda)
    assert segunda.getvalue().count("ya existe") == 2


def test_el_comando_exige_el_rol_propietario(settings) -> None:
    settings.DB_CONEXION = "aplicacion"
    with pytest.raises(CommandError, match="propietario"):
        call_command("preparar_particiones_auditoria")
