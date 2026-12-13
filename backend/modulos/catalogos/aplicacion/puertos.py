"""Puertos de `catalogos` (T030; research R2, R11). Los adaptadores están en
`catalogos/infraestructura/` (lectura con el ORM, versiones en PostgreSQL y caché en Redis)."""

from enum import StrEnum
from typing import Any, Protocol

Fila = dict[str, Any]


class Catalogo(StrEnum):
    """Los mismos nombres que `/admin/catalogos/{catalogo}` (contracts/api-sistema.yaml)."""

    FACULTADES = "facultades"
    ESCUELAS = "escuelas"
    REQUISITOS = "requisitos"
    PLAZOS = "plazos"
    DIAS_NO_LABORABLES = "dias-no-laborables"


class LectorCatalogos(Protocol):
    """Lee un catálogo completo de PostgreSQL, la fuente principal (Principio VI)."""

    def leer(self, catalogo: Catalogo) -> list[Fila]: ...


class VersionesCatalogos(Protocol):
    """Versión de cada catálogo, compartida por todas las réplicas y persistente (PostgreSQL).

    `incrementar` se ejecuta en la misma transacción que la modificación y después de ella: la
    nueva versión se hace visible a la vez que los datos nuevos. Las versiones nunca se repiten,
    ni siquiera cuando la transacción que incrementó se revierte."""

    def actual(self, catalogo: Catalogo) -> int: ...

    def incrementar(self, catalogo: Catalogo) -> int: ...


class CacheCatalogos(Protocol):
    """Caché de catálogos. Nunca lanza errores: si no está disponible, `obtener` devuelve None
    y `guardar` o `borrar` no hacen nada visible (la lectura sigue en PostgreSQL). `borrar` solo
    libera memoria: la coherencia la garantiza la versión de la clave, no el borrado."""

    def obtener(self, clave: str) -> list[Fila] | None: ...

    def guardar(self, clave: str, valor: list[Fila], segundos: int) -> None: ...

    def borrar(self, clave: str) -> None: ...
