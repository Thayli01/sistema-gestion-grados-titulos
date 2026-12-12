"""Auditoría de solo inserción (T017; Constitución, Principio III; research R10, R16).
Requiere PostgreSQL.

Cubre: la clave primaria real `(id, fecha_hora)` frente al modelo, el estado de las migraciones
y la introspección; las operaciones del ORM; los triggers contra UPDATE, DELETE y TRUNCATE en la
tabla y en cada partición; las particiones anuales; y los privilegios del rol de la aplicación,
que no puede vaciar ni alterar la auditoría.
"""

import datetime
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from zoneinfo import ZoneInfo

import pytest
from django.core.management.color import no_style
from django.db import DatabaseError, connection, models, transaction
from django.db.migrations.loader import MigrationLoader

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.compartido.aplicacion.puertos import EventoAuditoria
from modulos.compartido.infraestructura.rol_aplicacion import (
    aplicar_privilegios,
    asegurar_rol,
    particiones_sin_trigger_truncate,
)
from modulos.identidad.infraestructura.modelos import Usuario

pytestmark = pytest.mark.django_db
LIMA = ZoneInfo("America/Lima")
ROL_PRUEBA = "auditoria_prueba_app"
SOLO_INSERCION = "solo insercion"


def registro(**campos) -> RegistroAuditoria:
    datos = {"rol_activo": "ADMINISTRADOR", "accion": "PRUEBA", "entidad": "Prueba",
             "entidad_id": "1", **campos}
    return RegistroAuditoria.objects.create(**datos)


def ejecutar(sql: str, parametros=None) -> list[tuple]:
    with connection.cursor() as cursor:
        cursor.execute(sql, parametros)
        return cursor.fetchall() if cursor.description else []


@contextmanager
def falla(patron: str) -> Iterator[None]:
    """La sentencia falla y la transacción de la prueba sigue utilizable (savepoint)."""
    with pytest.raises(DatabaseError, match=patron), transaction.atomic():
        yield


def particion_de(fila: RegistroAuditoria) -> str:
    [(nombre,)] = ejecutar(
        "SELECT tableoid::regclass::text FROM auditoria_registro WHERE id = %s", [fila.id]
    )
    return nombre


# --- Clave primaria: modelo, migraciones e introspección --------------------------------------

def test_la_clave_primaria_del_modelo_es_la_de_la_base() -> None:
    pk = RegistroAuditoria._meta.pk
    assert isinstance(pk, models.CompositePrimaryKey)
    assert [campo.name for campo in pk.fields] == ["id", "fecha_hora"]
    with connection.cursor() as cursor:
        columnas = connection.introspection.get_primary_key_columns(cursor, "auditoria_registro")
    assert columnas == ["id", "fecha_hora"]


def test_el_estado_de_las_migraciones_coincide_con_el_modelo() -> None:
    estado = MigrationLoader(connection).project_state()
    modelo = estado.models[("auditoria", "registroauditoria")]
    assert isinstance(modelo.fields["pk"], models.CompositePrimaryKey)
    assert tuple(modelo.fields["pk"].field_names) == ("id", "fecha_hora")
    assert modelo.fields["id"].primary_key is False
    assert modelo.options["managed"] is False


def test_la_tabla_esta_particionada_por_fecha() -> None:
    assert ejecutar(
        "SELECT partstrat FROM pg_partitioned_table "
        "WHERE partrelid = 'auditoria_registro'::regclass"
    ) == [("r",)]


def test_el_modelo_no_tiene_campo_de_direccion_ip() -> None:
    with connection.cursor() as cursor:
        columnas = {c.name for c in connection.introspection.get_table_description(
            cursor, "auditoria_registro")}
    assert columnas == {"id", "fecha_hora", "usuario_id", "rol_activo", "accion", "entidad",
                        "entidad_id", "expediente_id", "resumen"}


def test_flush_no_vacia_la_auditoria() -> None:
    """Django no gestiona la tabla: `flush` (pruebas transaccionales) no la incluye, así que la
    protección contra TRUNCATE no necesita excepciones para las pruebas."""
    tablas = connection.introspection.django_table_names(only_existing=True)
    assert "auditoria_registro" not in tablas
    assert not any("auditoria_registro" in s for s in connection.ops.sql_flush(no_style(), tablas))


# --- Operaciones del ORM ---------------------------------------------------------------------

def test_consultas_del_orm_con_la_clave_compuesta() -> None:
    fila = registro()
    assert fila.pk == (fila.id, fila.fecha_hora)
    assert RegistroAuditoria.objects.get(pk=fila.pk).accion == "PRUEBA"
    assert RegistroAuditoria.objects.get(id=fila.id).pk == fila.pk
    assert RegistroAuditoria.objects.filter(pk__in=[fila.pk]).count() == 1
    fila.refresh_from_db()
    otros = RegistroAuditoria.objects.bulk_create(
        [RegistroAuditoria(rol_activo="", accion="LOTE", entidad="Prueba") for _ in range(3)]
    )
    assert RegistroAuditoria.objects.filter(accion="LOTE").count() == len(otros) == 3


def test_update_del_orm_falla_por_el_trigger() -> None:
    fila = registro()
    with falla(SOLO_INSERCION):
        RegistroAuditoria.objects.filter(pk=fila.pk).update(accion="ALTERADA")
    with falla(SOLO_INSERCION):
        fila.accion = "ALTERADA"
        fila.save()
    fila.refresh_from_db()
    assert fila.accion == "PRUEBA"


def test_delete_del_orm_y_sql_falla_por_el_trigger() -> None:
    fila = registro()
    with falla(SOLO_INSERCION):
        fila.delete()
    with falla(SOLO_INSERCION):
        RegistroAuditoria.objects.all().delete()
    with falla(SOLO_INSERCION):
        ejecutar("DELETE FROM auditoria_registro")
    assert RegistroAuditoria.objects.filter(pk=fila.pk).exists()


def test_acepta_referencias_a_entidades_inexistentes() -> None:
    """Sin integridad referencial: un registro conservado se reincorpora aunque la entidad no
    exista en una base restaurada (research R16)."""
    usuario_id, expediente_id = uuid.uuid4(), uuid.uuid4()
    registro(usuario_id=usuario_id, expediente_id=expediente_id, entidad_id=str(expediente_id))
    assert RegistroAuditoria.objects.filter(usuario_id=usuario_id).count() == 1


def test_auditor_filtra_el_resumen_y_valida_el_usuario() -> None:
    usuario = Usuario.objects.create_user(
        dni="12345678", correo="a@ejemplo.test", password="x", nombres="A",
        apellido_paterno="B", apellido_materno="C",
    )
    AuditorPostgres().registrar(EventoAuditoria(
        accion="LOGIN", entidad="Usuario", entidad_id=str(usuario.pk), rol_activo="ESTUDIANTE",
        usuario_id=usuario.pk, resumen={"clave": "secreta", "ip": "10.0.0.1", "resultado": "OK"},
    ))
    assert RegistroAuditoria.objects.get(usuario_id=usuario.pk).resumen == {"resultado": "OK"}
    with pytest.raises(ValueError, match="no existe"):
        AuditorPostgres().registrar(EventoAuditoria(
            accion="LOGIN", entidad="Usuario", entidad_id="x", rol_activo="",
            usuario_id=uuid.uuid4(),
        ))


# --- TRUNCATE y particiones -------------------------------------------------------------------

def test_truncate_falla_en_la_tabla_y_en_la_particion_por_defecto() -> None:
    fila = registro()
    for tabla in ("auditoria_registro", "auditoria_registro_resto"):
        with falla(f"{SOLO_INSERCION}: TRUNCATE"):
            ejecutar(f"TRUNCATE {tabla}")
        with falla(f"{SOLO_INSERCION}: TRUNCATE"):
            ejecutar(f"TRUNCATE {tabla} CASCADE")
    assert RegistroAuditoria.objects.filter(pk=fila.pk).exists()


def test_particion_anual_recibe_sus_filas_y_queda_protegida() -> None:
    for _ in range(2):  # idempotente
        assert ejecutar("SELECT auditoria_crear_particion_anual(2099)") == [
            ("auditoria_registro_2099",)
        ]
    inicio = registro(fecha_hora=datetime.datetime(2099, 1, 1, 0, 0, tzinfo=LIMA))
    anterior = registro(fecha_hora=datetime.datetime(2098, 12, 31, 23, 59, tzinfo=LIMA))
    assert particion_de(inicio) == "auditoria_registro_2099"
    assert particion_de(anterior) == "auditoria_registro_resto"
    assert RegistroAuditoria.objects.get(pk=inicio.pk).id == inicio.id  # el ORM la ve igual

    with falla(SOLO_INSERCION):
        ejecutar("UPDATE auditoria_registro_2099 SET accion = 'X'")
    with falla(SOLO_INSERCION):
        ejecutar("DELETE FROM auditoria_registro_2099")
    with falla(f"{SOLO_INSERCION}: TRUNCATE"):
        ejecutar("TRUNCATE auditoria_registro_2099")
    assert ejecutar(
        "SELECT has_table_privilege('public', 'auditoria_registro_2099', 'SELECT')"
    ) == [(False,)]


def test_no_crea_la_particion_de_un_anio_que_ya_tiene_filas_por_defecto() -> None:
    """Limitación documentada: la partición se crea antes de que llegue el año; nunca se mueven
    ni borran registros para crearla."""
    registro(fecha_hora=datetime.datetime(2096, 5, 1, tzinfo=LIMA))
    with falla("default partition"):
        ejecutar("SELECT auditoria_crear_particion_anual(2096)")


def test_toda_particion_tiene_trigger_contra_truncate_y_se_repara() -> None:
    with connection.cursor() as cursor:
        assert particiones_sin_trigger_truncate(cursor, "auditoria_registro") == []
    ejecutar(
        "CREATE TABLE auditoria_registro_2097 PARTITION OF auditoria_registro "
        "FOR VALUES FROM ('2097-01-01 00:00-05') TO ('2098-01-01 00:00-05')"
    )
    with connection.cursor() as cursor:
        assert particiones_sin_trigger_truncate(cursor, "auditoria_registro") == [
            "auditoria_registro_2097"
        ]
        asegurar_rol(cursor, ROL_PRUEBA, None)
        assert aplicar_privilegios(cursor, ROL_PRUEBA) == ["auditoria_registro_2097"]
        assert particiones_sin_trigger_truncate(cursor, "auditoria_registro") == []
    with falla(f"{SOLO_INSERCION}: TRUNCATE"):
        ejecutar("TRUNCATE auditoria_registro_2097")


# --- Rol de la aplicación ---------------------------------------------------------------------

@pytest.fixture
def rol_aplicacion() -> str:
    """El rol de la aplicación, con los mismos privilegios que `preparar_rol_aplicacion`. Se
    crea dentro de la transacción de la prueba y desaparece con ella."""
    ejecutar("SELECT auditoria_crear_particion_anual(2099)")
    with connection.cursor() as cursor:
        asegurar_rol(cursor, ROL_PRUEBA, None)
        aplicar_privilegios(cursor, ROL_PRUEBA)
    return ROL_PRUEBA


@contextmanager
def como(rol: str) -> Iterator[None]:
    with transaction.atomic():
        ejecutar(f'SET LOCAL ROLE "{rol}"')
        yield


def test_el_rol_de_la_aplicacion_no_es_privilegiado(rol_aplicacion: str) -> None:
    assert ejecutar(
        "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls "
        "FROM pg_roles WHERE rolname = %s", [rol_aplicacion]
    ) == [(False, False, False, False, False)]
    assert ejecutar("SELECT count(*) FROM pg_class WHERE relowner = %s::regrole",
                    [rol_aplicacion]) == [(0,)]


def test_el_rol_de_la_aplicacion_inserta_y_consulta(rol_aplicacion: str) -> None:
    with como(rol_aplicacion):
        fila = registro(accion="DESDE_APLICACION")
        assert RegistroAuditoria.objects.filter(pk=fila.pk).exists()
        registro(fecha_hora=datetime.datetime(2099, 3, 1, tzinfo=LIMA))  # en la partición


@pytest.mark.parametrize(
    ("sentencia", "error"),
    [
        ("UPDATE auditoria_registro SET accion = 'X'", "permission denied"),
        ("DELETE FROM auditoria_registro", "permission denied"),
        ("TRUNCATE auditoria_registro", "permission denied"),
        ("TRUNCATE auditoria_registro_resto", "permission denied"),
        ("TRUNCATE auditoria_registro_2099", "permission denied"),
        ("DELETE FROM auditoria_registro_resto", "permission denied"),
        ("SELECT * FROM auditoria_registro_resto", "permission denied"),
        ("INSERT INTO auditoria_registro_resto (id, fecha_hora, rol_activo, accion, entidad, "
         "entidad_id, resumen) VALUES (gen_random_uuid(), now(), '', 'X', 'X', '', '{}')",
         "permission denied"),
        ("ALTER TABLE auditoria_registro DISABLE TRIGGER ALL", "must be owner"),
        ("ALTER TABLE auditoria_registro_resto DISABLE TRIGGER ALL", "must be owner"),
        ("DROP TABLE auditoria_registro", "must be owner"),
        ("SET session_replication_role = replica", "permission denied"),
        ("SELECT auditoria_crear_particion_anual(2095)", "permission denied"),
        ("TRUNCATE django_session", "permission denied"),
        ("CREATE TABLE intrusa (id int)", "permission denied"),
        ("INSERT INTO django_migrations (app, name, applied) VALUES ('x', 'x', now())",
         "permission denied"),
    ],
)
def test_el_rol_de_la_aplicacion_no_puede_vaciar_ni_alterar_la_auditoria(
    rol_aplicacion: str, sentencia: str, error: str
) -> None:
    fila = registro()
    with pytest.raises(DatabaseError, match=error), como(rol_aplicacion):
        ejecutar(sentencia)
    assert RegistroAuditoria.objects.filter(pk=fila.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_las_pruebas_transaccionales_terminan_sin_vaciar_la_auditoria() -> None:
    """Esta prueba confirma la transacción; al terminar, pytest-django ejecuta `flush`, que no
    toca la auditoría (si lo hiciera, el trigger contra TRUNCATE haría fallar la prueba)."""
    registro(accion="PRUEBA_TRANSACCIONAL")
    assert RegistroAuditoria.objects.filter(accion="PRUEBA_TRANSACCIONAL").exists()
