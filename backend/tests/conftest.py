"""Configuración base de pytest-django (research R13).

La configuración de Django se toma de `config.settings.pruebas` (ver `pyproject.toml`).
Las fixtures compartidas por varias historias se agregan aquí a medida que se necesiten.
"""

from collections.abc import Iterator
from typing import Any

import pytest


def claves_de_pruebas() -> Any:
    """Cliente de Redis y patrón de las claves de las pruebas (prefijo "pruebas", pruebas.py)."""
    from django.core.cache import caches

    cache = caches["default"]
    return cache._cache.get_client(write=True), f"{cache.key_prefix}:*"


@pytest.fixture(autouse=True)
def cache_de_catalogos_limpia() -> Iterator[None]:
    """Cada prueba empieza sin claves de catálogos en Redis y con el adaptador disponible: la
    base se revierte entre pruebas, pero Redis no (research R11). Solo toca las claves con el
    prefijo de las pruebas; si Redis no está disponible, no hace nada."""
    from modulos.catalogos.infraestructura import invalidacion

    invalidacion._cache._pausa_hasta = 0.0
    try:
        cliente, patron = claves_de_pruebas()
        claves = list(cliente.scan_iter(match=patron, count=500))
        if claves:
            cliente.delete(*claves)
    except Exception:  # noqa: BLE001 - sin Redis, las pruebas que lo necesitan lo indican
        pass
    yield
