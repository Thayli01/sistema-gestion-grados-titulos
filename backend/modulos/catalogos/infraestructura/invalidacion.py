"""Construcción del servicio de catálogos e invalidación automática de la caché (T030).

Cuándo se invalida la clave de un catálogo:
1. `post_save` y `post_delete` de sus modelos (incluido `QuerySet.delete()`, que envía las señales
   por cada fila);
2. operaciones masivas que no envían señales: `update`, `bulk_create` y `bulk_update` de su
   `QuerySet` (`CatalogoQuerySet`);
3. después de `migrate` (`post_migrate`), por si una migración de datos los modificó;
4. con SQL directo: no hay señal posible, se ejecuta `manage.py invalidar_cache_catalogos`.

Invalidar incrementa la versión del catálogo en PostgreSQL, en la misma transacción y después de
la modificación (las señales y `CatalogoQuerySet` se ejecutan tras escribir las filas). Ver
`aplicacion/servicios.py`: no hace falta repetirla al confirmar ni guardar pendientes en memoria.
"""

from collections.abc import Iterable
from typing import Any

from django.db import models

from modulos.catalogos.aplicacion.puertos import Catalogo
from modulos.catalogos.aplicacion.servicios import ServicioCatalogos

from .cache import CacheCatalogosRedis
from .lector import LectorCatalogosOrm
from .versiones import VersionesCatalogosPg, tabla_existe

_cache = CacheCatalogosRedis()  # uno por proceso: conserva la pausa tras un fallo de Redis


def obtener_servicio() -> ServicioCatalogos:
    return ServicioCatalogos(LectorCatalogosOrm(), _cache, VersionesCatalogosPg())


def invalidar(catalogos: Iterable[Catalogo] = tuple(Catalogo)) -> None:
    obtener_servicio().invalidar(catalogos)


def catalogo_de(modelo: type[models.Model]) -> Catalogo:
    from .lector import MODELO_POR_CATALOGO

    for catalogo, clase in MODELO_POR_CATALOGO.items():
        if issubclass(modelo, clase):
            return catalogo
    raise LookupError(f"{modelo.__name__} no es un catálogo.")


def al_modificar(sender: type[models.Model], **kwargs: Any) -> None:
    invalidar([catalogo_de(sender)])


def tras_migrar(**kwargs: Any) -> None:
    if tabla_existe():  # no existe si se revirtieron las migraciones de catalogos
        invalidar()
