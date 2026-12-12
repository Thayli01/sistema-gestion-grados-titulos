"""Comprobación previa al arranque de una réplica (Gunicorn `on_starting`; research R10, R19).
Requiere PostgreSQL."""

import pytest
from django.db import DatabaseError, connection, transaction

from modulos.compartido.infraestructura import arranque
from modulos.compartido.infraestructura.rol_aplicacion import aplicar_privilegios, asegurar_rol

pytestmark = pytest.mark.django_db
ROL = "arranque_prueba_app"


@pytest.fixture
def como_rol_aplicacion():
    with connection.cursor() as cursor:
        asegurar_rol(cursor, ROL, None)
        aplicar_privilegios(cursor, ROL)
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(f'SET LOCAL ROLE "{ROL}"')
        yield


def test_con_el_rol_de_la_aplicacion_y_migraciones_al_dia_arranca(como_rol_aplicacion) -> None:
    assert arranque.problemas_de_arranque() == []


def test_con_el_propietario_superusuario_no_arranca() -> None:
    """Las pruebas se conectan como propietario (superusuario en el contenedor y en CI)."""
    problemas = " ".join(arranque.problemas_de_arranque())
    assert "propietario de auditoria_registro" in problemas
    assert "superusuario" in problemas


def test_con_migraciones_pendientes_no_arranca(como_rol_aplicacion, monkeypatch) -> None:
    monkeypatch.setattr(arranque.MigrationExecutor, "migration_plan",
                        lambda self, objetivos: [("auditoria", "0003_ficticia")])
    [problema] = arranque.problemas_de_arranque()
    assert "1 migraciones sin aplicar" in problema and "migrador" in problema


def test_si_la_base_no_responde_no_arranca(monkeypatch) -> None:
    def fallar(self, objetivos):
        raise DatabaseError('password authentication failed for user "app"')

    monkeypatch.setattr(arranque.MigrationExecutor, "migration_plan", fallar)
    [problema] = arranque.problemas_de_arranque()
    assert "No se pudo usar la base de datos" in problema and "migrador" in problema
