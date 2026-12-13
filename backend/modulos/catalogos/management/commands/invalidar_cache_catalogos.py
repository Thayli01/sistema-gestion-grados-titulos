"""Invalida la caché de catálogos (T030; research R11).

Necesario solo cuando un catálogo se modifica con SQL directo, que no envía señales:

    docker compose exec backend python manage.py invalidar_cache_catalogos [catalogo ...]

Sin argumentos invalida todos. Las demás modificaciones (ORM, operaciones masivas, migraciones)
invalidan solas.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from modulos.catalogos.aplicacion.puertos import Catalogo
from modulos.catalogos.infraestructura.invalidacion import obtener_servicio


class Command(BaseCommand):
    help = "Invalida la caché de uno o todos los catálogos."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("catalogos", nargs="*", choices=[c.value for c in Catalogo])

    def handle(self, *args: Any, **opciones: Any) -> None:
        catalogos = [Catalogo(c) for c in opciones["catalogos"]] or list(Catalogo)
        obtener_servicio().invalidar(catalogos)
        self.stdout.write("Caché invalidada: " + ", ".join(c.value for c in catalogos) + ".")
