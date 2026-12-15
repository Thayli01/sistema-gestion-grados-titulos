"""Prepara las particiones anuales de la auditoría: año actual y siguiente (research R10).

Lo ejecuta el servicio `migrador`, con el rol propietario, después de `migrate`:

    docker compose run --rm migrador

El año se toma del reloj real en hora de Lima, no de la fecha fijada para demostraciones: la
partición depende de la fecha en que PostgreSQL guarda cada registro. Es idempotente.
"""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from modulos.auditoria.infraestructura.particiones import Resultado, preparar_particion


class Command(BaseCommand):
    help = "Crea, si faltan, las particiones de auditoría del año actual y del siguiente."

    def handle(self, *args: Any, **opciones: Any) -> None:
        if settings.DB_CONEXION != "propietario":
            raise CommandError("Ejecute este comando con DB_CONEXION=propietario (migrador).")

        actual = timezone.localdate().year
        for anio in (actual, actual + 1):
            with transaction.atomic(), connection.cursor() as cursor:
                estado = preparar_particion(cursor, anio)
            if estado.resultado is Resultado.CREADA:
                self.stdout.write(f"Partición {estado.nombre} creada.")
            elif estado.resultado is Resultado.EXISTENTE:
                self.stdout.write(f"Partición {estado.nombre} ya existe.")
            else:
                self.stdout.write(self.style.WARNING(
                    f"Partición {estado.nombre} no creada: la partición por defecto ya tiene "
                    f"registros de {anio}. Esos registros se conservan donde están."
                ))
