"""Adaptador `CacheCatalogos` sobre la caché de Django en Redis (T030; research R11).

Nunca interrumpe la operación:
- tiempos de espera cortos y sin reintentos (settings `CACHES`);
- tras un fallo, no vuelve a consultar Redis durante `PAUSA_TRAS_FALLO` segundos en este proceso
  (las lecturas van directo a PostgreSQL y no esperan el tiempo de espera en cada solicitud).

No guarda invalidaciones pendientes: la invalidación es la versión del catálogo en PostgreSQL
(`versiones.py`), que forma parte de la clave. Un borrado que no llega a Redis solo deja una
clave que ya nadie lee y que el TTL elimina.
"""

import logging
import time
from typing import Any

from django.core.cache import caches

from modulos.catalogos.aplicacion.puertos import Fila

registro = logging.getLogger(__name__)
PAUSA_TRAS_FALLO = 30.0


class CacheCatalogosRedis:
    def __init__(self, alias: str = "default", reloj: Any = time.monotonic) -> None:
        self._alias = alias
        self._reloj = reloj
        self._pausa_hasta = 0.0

    @property
    def _cache(self) -> Any:
        return caches[self._alias]

    def _disponible(self) -> bool:
        return self._reloj() >= self._pausa_hasta

    def _fallo(self, operacion: str, error: Exception) -> None:
        self._pausa_hasta = self._reloj() + PAUSA_TRAS_FALLO
        registro.warning(
            "Caché de catálogos no disponible (%s: %s); se lee de PostgreSQL durante %.0f s.",
            operacion, type(error).__name__, PAUSA_TRAS_FALLO,
        )

    def obtener(self, clave: str) -> list[Fila] | None:
        if not self._disponible():
            return None
        try:
            valor = self._cache.get(clave)
        except Exception as error:  # noqa: BLE001 - cualquier fallo de Redis
            self._fallo("leer", error)
            return None
        return valor if isinstance(valor, list) else None

    def guardar(self, clave: str, valor: list[Fila], segundos: int) -> None:
        if not self._disponible():
            return
        try:
            self._cache.set(clave, valor, timeout=segundos)
        except Exception as error:  # noqa: BLE001
            self._fallo("guardar", error)

    def borrar(self, clave: str) -> None:
        if not self._disponible():
            return
        try:
            self._cache.delete(clave)
        except Exception as error:  # noqa: BLE001
            self._fallo("borrar", error)
