"""Comando `preparar_rol_aplicacion` (research R10, R19). Requiere PostgreSQL.

El rol se crea dentro de la transacción de la prueba y desaparece con ella.
"""

import pytest
from django.core.management import CommandError, call_command
from django.db import connection

pytestmark = pytest.mark.django_db
ROL = "comando_prueba_app"
CLAVE = "clave-ficticia-de-prueba-1234567890"


def consultar(sql: str, parametros=None) -> list[tuple]:
    with connection.cursor() as cursor:
        cursor.execute(sql, parametros)
        return cursor.fetchall()


@pytest.fixture
def credenciales(settings):
    settings.POSTGRES_APP_USER = ROL
    settings.POSTGRES_APP_PASSWORD = CLAVE
    settings.DB_CONEXION = "propietario"
    return settings


def test_crea_el_rol_con_login_sin_privilegios_y_clave_scram(credenciales, capsys) -> None:
    call_command("preparar_rol_aplicacion")
    assert f"Rol {ROL} creado." in capsys.readouterr().out
    [(login, superusuario, clave)] = consultar(
        "SELECT rolcanlogin, rolsuper, rolpassword FROM pg_authid WHERE rolname = %s", [ROL]
    )
    assert login is True and superusuario is False
    assert clave.startswith("SCRAM-SHA-256$") and CLAVE not in clave
    assert consultar(
        "SELECT has_table_privilege(%s, 'auditoria_registro', 'INSERT'),"
        " has_table_privilege(%s, 'auditoria_registro', 'DELETE'),"
        " has_table_privilege(%s, 'auditoria_registro', 'TRUNCATE'),"
        " has_table_privilege(%s, 'django_session', 'DELETE'),"
        " has_table_privilege(%s, 'django_migrations', 'INSERT')",
        [ROL] * 5,
    ) == [(True, False, False, True, False)]

    call_command("preparar_rol_aplicacion")  # idempotente
    assert f"Rol {ROL} actualizado." in capsys.readouterr().out


def test_version_de_cache_de_catalogos_solo_se_consulta_e_incrementa(credenciales) -> None:
    call_command("preparar_rol_aplicacion")
    tabla = "catalogos_version_cache"
    secuencia = "catalogos_version_cache_seq"
    privilegios_tabla = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES",
                         "TRIGGER")
    assert [
        consultar("SELECT has_table_privilege(%s, %s, %s)", [ROL, tabla, p])[0][0]
        for p in privilegios_tabla
    ] == [True, True, True, False, False, False, False]
    assert [
        consultar("SELECT has_sequence_privilege(%s, %s, %s)", [ROL, secuencia, p])[0][0]
        for p in ("USAGE", "SELECT", "UPDATE")
    ] == [True, False, False]


@pytest.mark.parametrize("falta", ["POSTGRES_APP_USER", "POSTGRES_APP_PASSWORD"])
def test_exige_las_credenciales_del_rol(credenciales, falta: str) -> None:
    setattr(credenciales, falta, "")
    with pytest.raises(CommandError, match="POSTGRES_APP_USER y POSTGRES_APP_PASSWORD"):
        call_command("preparar_rol_aplicacion")


def test_solo_con_la_conexion_del_propietario(credenciales) -> None:
    credenciales.DB_CONEXION = "aplicacion"
    with pytest.raises(CommandError, match="DB_CONEXION=propietario"):
        call_command("preparar_rol_aplicacion")


@pytest.mark.parametrize("nombre", ["Mayusculas", "con-guion", "x; DROP TABLE y", ""])
def test_rechaza_nombres_de_rol_invalidos(credenciales, nombre: str) -> None:
    credenciales.POSTGRES_APP_USER = nombre or "a" * 70
    with pytest.raises(CommandError):
        call_command("preparar_rol_aplicacion")


def test_el_rol_no_puede_ser_el_propietario(credenciales) -> None:
    [(propietario,)] = consultar("SELECT current_user")
    credenciales.POSTGRES_APP_USER = propietario
    with pytest.raises(CommandError, match="propietario"):
        call_command("preparar_rol_aplicacion")
