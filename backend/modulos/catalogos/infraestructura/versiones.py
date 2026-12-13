"""Adaptador `VersionesCatalogos` en PostgreSQL (T030; research R11).

- `actual`: una lectura por clave primaria; sin fila, la versión es 0.
- `incrementar`: toma un valor nuevo de la secuencia `catalogos_version_cache_seq`. Se ejecuta en
  la conexión y la transacción de la modificación: la versión nueva se confirma o se revierte
  junto con los datos. La fila queda bloqueada hasta el final de esa transacción, así que dos
  modificaciones del mismo catálogo se ordenan; las lecturas no esperan (MVCC).
"""

from django.db import connection

from modulos.catalogos.aplicacion.puertos import Catalogo

TABLA = "catalogos_version_cache"


class VersionesCatalogosPg:
    def actual(self, catalogo: Catalogo) -> int:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT version FROM {TABLA} WHERE catalogo = %s", [catalogo.value]
            )
            fila = cursor.fetchone()
        return int(fila[0]) if fila else 0

    def incrementar(self, catalogo: Catalogo) -> int:
        with connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {TABLA} (catalogo, version)"
                " VALUES (%s, nextval('catalogos_version_cache_seq'))"
                " ON CONFLICT (catalogo) DO UPDATE SET version = EXCLUDED.version"
                " RETURNING version",
                [catalogo.value],
            )
            fila = cursor.fetchone()
        assert fila is not None
        return int(fila[0])


def tabla_existe() -> bool:
    return TABLA in connection.introspection.table_names()
