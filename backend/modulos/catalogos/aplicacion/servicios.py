"""Lectura de catálogos con caché (T030; research R11; Constitución, Principio VI).

- Una clave por catálogo completo y versión (`catalogos:<catalogo>:v<versión>`), con TTL de 1
  hora. Los catálogos son tablas pequeñas: las consultas filtran en memoria.
- La versión de cada catálogo está en PostgreSQL (`VersionesCatalogos`), compartida por todas
  las réplicas. Cada lectura consulta primero la versión (una fila por clave primaria) y después
  la clave de esa versión.
- Invalidar es incrementar la versión, en la misma transacción que la modificación. Por eso:
  1. una lectura que empezó antes de la modificación guarda los datos antiguos bajo la versión
     anterior, que ya nadie lee (no puede volver a publicar una versión obsoleta);
  2. la invalidación no se pierde si Redis no responde ni si la réplica se reinicia: está en
     PostgreSQL, no en la memoria del proceso;
  3. si la transacción se revierte, la versión vuelve a la anterior, cuyos datos siguen siendo
     válidos.
  Borrar la clave anterior solo libera memoria; si falla, el TTL la elimina.
- PostgreSQL es la fuente principal: si la caché no responde, se lee de la base sin interrumpir
  la operación.
- La infraestructura invalida al guardar o borrar (señales), en las operaciones masivas, tras
  las migraciones y con `manage.py invalidar_cache_catalogos` cuando se modifica con SQL directo.
- Solo datos de catálogos: nunca expedientes, documentos ni datos personales.
"""

from collections.abc import Iterable
from datetime import date
from typing import Any

from .puertos import CacheCatalogos, Catalogo, Fila, LectorCatalogos, VersionesCatalogos

TTL_SEGUNDOS = 3600
PREFIJO = "catalogos:"


def clave_de(catalogo: Catalogo, version: int) -> str:
    return f"{PREFIJO}{catalogo.value}:v{version}"


class ServicioCatalogos:
    def __init__(
        self,
        lector: LectorCatalogos,
        cache: CacheCatalogos,
        versiones: VersionesCatalogos,
        ttl: int = TTL_SEGUNDOS,
    ) -> None:
        self._lector = lector
        self._cache = cache
        self._versiones = versiones
        self._ttl = ttl

    # --- Lectura e invalidación ---------------------------------------------------------------

    def listar(self, catalogo: Catalogo) -> list[Fila]:
        # La versión se lee ANTES que las filas: las filas leídas nunca son más antiguas que la
        # versión bajo la que se guardan.
        clave = clave_de(catalogo, self._versiones.actual(catalogo))
        filas = self._cache.obtener(clave)
        if filas is None:
            filas = self._lector.leer(catalogo)
            self._cache.guardar(clave, filas, self._ttl)
        return filas

    def invalidar(self, catalogos: Iterable[Catalogo] = tuple(Catalogo)) -> None:
        """Debe llamarse después de modificar el catálogo y en la misma transacción."""
        for catalogo in catalogos:
            anterior = self._versiones.actual(catalogo)
            self._versiones.incrementar(catalogo)
            self._cache.borrar(clave_de(catalogo, anterior))

    # --- Consultas -----------------------------------------------------------------------------

    def facultades(self, solo_activas: bool = True) -> list[Fila]:
        return [f for f in self.listar(Catalogo.FACULTADES) if f["activa"] or not solo_activas]

    def escuelas(self, facultad_id: int | None = None, solo_activas: bool = True) -> list[Fila]:
        return [
            e
            for e in self.listar(Catalogo.ESCUELAS)
            if (e["activa"] or not solo_activas)
            and (facultad_id is None or e["facultad_id"] == facultad_id)
        ]

    def requisitos(
        self, procedimiento: str, escuela_id: int | None = None, subproceso: str | None = None
    ) -> list[Fila]:
        """Requisitos vigentes del procedimiento (ajuste por escuela, Art. 1; data-model §2).

        Regla actual:
        - los requisitos generales (sin escuela) aplican a todas las escuelas;
        - un requisito VIGENTE de la escuela con el mismo código reemplaza al general;
        - un requisito NO vigente se ignora, como si no existiera: si la escuela tiene uno no
          vigente y existe el general vigente, aplica el general. El modelo de datos no define
          cómo excluir un requisito general en una escuela (pendiente, data-model §2)."""
        vigentes = [
            r
            for r in self.listar(Catalogo.REQUISITOS)
            if r["vigente"]
            and r["procedimiento"] == procedimiento
            and (subproceso is None or r["subproceso"] == subproceso)
        ]
        por_codigo: dict[str, Fila] = {
            r["codigo"]: r for r in vigentes if r["escuela_id"] is None
        }
        if escuela_id is not None:
            por_codigo.update(
                {r["codigo"]: r for r in vigentes if r["escuela_id"] == escuela_id}
            )
        return sorted(por_codigo.values(), key=lambda r: str(r["codigo"]))

    def parametro_plazo(self, codigo: str, escuela_id: int | None = None) -> Fila | None:
        """El parámetro de la escuela si existe; si no, el general (Art. 1)."""
        candidatos = [p for p in self.listar(Catalogo.PLAZOS) if p["codigo"] == codigo]
        propio = [p for p in candidatos if escuela_id is not None and p["escuela_id"] == escuela_id]
        general = [p for p in candidatos if p["escuela_id"] is None]
        elegidos = propio or general
        return elegidos[0] if elegidos else None

    def dias_no_laborables(self) -> list[date]:
        fechas: list[Any] = [d["fecha"] for d in self.listar(Catalogo.DIAS_NO_LABORABLES)]
        return [f if isinstance(f, date) else date.fromisoformat(str(f)) for f in fechas]
