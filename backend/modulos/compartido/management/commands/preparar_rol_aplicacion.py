"""Crea o actualiza el rol de PostgreSQL de la aplicación y sus privilegios mínimos.

Lo ejecuta el servicio `migrador`, con el rol propietario, después de `migrate`:

    docker compose run --rm migrador

Lee POSTGRES_APP_USER y POSTGRES_APP_PASSWORD. La clave se convierte en un verificador SCRAM en
el cliente (libpq), así que nunca viaja ni queda en los registros de PostgreSQL en texto plano.
"""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from modulos.compartido.infraestructura.rol_aplicacion import (
    TABLAS_SOLO_INSERCION,
    aplicar_privilegios,
    asegurar_rol,
)


class Command(BaseCommand):
    help = "Crea o actualiza el rol de PostgreSQL de la aplicación (privilegios mínimos)."

    def handle(self, *args: Any, **opciones: Any) -> None:
        rol = settings.POSTGRES_APP_USER
        clave = settings.POSTGRES_APP_PASSWORD
        if not rol or not clave:
            raise CommandError("Defina POSTGRES_APP_USER y POSTGRES_APP_PASSWORD.")
        if settings.DB_CONEXION != "propietario":
            raise CommandError("Ejecute este comando con DB_CONEXION=propietario (migrador).")

        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_get_userbyid(relowner) = current_user FROM pg_class "
                "WHERE oid = %s::regclass",
                [TABLAS_SOLO_INSERCION[0]],
            )
            fila = cursor.fetchone()
            if not fila or not fila[0]:
                raise CommandError("Debe ejecutarse con el rol propietario de las tablas.")

        pgconn = connection.connection.pgconn  # type: ignore[union-attr]
        verificador = pgconn.encrypt_password(
            clave.encode(), rol.encode(), b"scram-sha-256"
        ).decode()
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                creado = asegurar_rol(cursor, rol, verificador)
                reparadas = aplicar_privilegios(cursor, rol)
        except ValueError as error:
            raise CommandError(str(error)) from error

        self.stdout.write(f"Rol {rol} {'creado' if creado else 'actualizado'}.")
        if reparadas:
            self.stdout.write(f"Trigger contra TRUNCATE agregado a: {', '.join(reparadas)}.")
