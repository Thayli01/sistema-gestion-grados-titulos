"""Administración de catálogos (T083; FR-029; research R5, R11).

Reglas propias de la administración; la validación de cada campo (tipos, opciones y unicidad) la
hace el adaptador de infraestructura:
- No se eliminan elementos: se desactivan (`activa`, `vigente`). Así los expedientes y la
  auditoría conservan sus referencias.
- El código de un elemento no cambia una vez creado: lo usan las máquinas de estado, los
  verificadores y los parámetros congelados de los expedientes. Tampoco cambian el procedimiento
  ni el subproceso de un requisito.
- Un plazo por escuela solo ajusta un plazo general existente (Art. 1, adaptación por escuela):
  un código nuevo no lo usaría ninguna etapa.
- Los cambios solo rigen para los expedientes nuevos: los expedientes en curso conservan sus
  parámetros congelados (research R5). La caché se invalida al guardar (research R11).
Cada alta y cada modificación quedan auditadas, con los nombres de los campos cambiados.
"""

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from typing import Any, Protocol

from modulos.compartido.dominio.errores import NoEncontrado, ReglaNegocioViolada

CATALOGOS = ("facultades", "escuelas", "requisitos", "plazos", "dias-no-laborables")
INMUTABLES: dict[str, frozenset[str]] = {
    "facultades": frozenset({"codigo"}),
    "escuelas": frozenset({"codigo"}),
    "requisitos": frozenset({"codigo", "procedimiento", "subproceso"}),
    "plazos": frozenset({"codigo"}),
    "dias-no-laborables": frozenset(),
}


class RepositorioAdminCatalogos(Protocol):
    def transaccion(self) -> AbstractContextManager[None]: ...

    def obtener(self, catalogo: str, elemento_id: str) -> dict[str, Any] | None: ...

    def crear(self, catalogo: str, datos: Mapping[str, Any]) -> dict[str, Any]: ...

    def actualizar(
        self, catalogo: str, elemento_id: str, datos: Mapping[str, Any]
    ) -> dict[str, Any]: ...

    def existe_plazo_general(self, codigo: str) -> bool: ...


# Acción, catálogo, identificador y resumen.
AuditarCatalogo = Callable[[str, str, str, Mapping[str, Any]], None]


def _exigir_catalogo(catalogo: str) -> None:
    if catalogo not in CATALOGOS:
        raise NoEncontrado("El catálogo no existe.")


class AdministrarCatalogos:
    def __init__(self, repo: RepositorioAdminCatalogos, auditar: AuditarCatalogo) -> None:
        self.repo, self.auditar = repo, auditar

    def crear(self, catalogo: str, datos: Mapping[str, Any]) -> dict[str, Any]:
        _exigir_catalogo(catalogo)
        with self.repo.transaccion():
            self._validar_plazo_por_escuela(catalogo, datos)
            creado = self.repo.crear(catalogo, datos)
            self.auditar(
                "CATALOGO_CREADO", catalogo, str(creado["id"]),
                {"catalogo": catalogo, "campos": sorted(datos)},
            )
            return creado

    def actualizar(
        self, catalogo: str, elemento_id: str, datos: Mapping[str, Any]
    ) -> dict[str, Any]:
        _exigir_catalogo(catalogo)
        with self.repo.transaccion():
            actual = self.repo.obtener(catalogo, elemento_id)
            if actual is None:
                raise NoEncontrado("El elemento del catálogo no existe.")
            cambiados = sorted(
                campo for campo, valor in datos.items()
                if campo in actual and str(actual[campo]) != str(valor)
            )
            fijos = [c for c in cambiados if c in INMUTABLES[catalogo]]
            if fijos:
                raise ReglaNegocioViolada(
                    "El código no se modifica: desactive el elemento y cree otro si es necesario.",
                    codigo="CAMPO_NO_MODIFICABLE",
                    campos={c: ["No se puede modificar."] for c in fijos},
                )
            self._validar_plazo_por_escuela(catalogo, {**actual, **datos})
            actualizado = self.repo.actualizar(catalogo, elemento_id, datos)
            self.auditar(
                "CATALOGO_MODIFICADO", catalogo, elemento_id,
                {"catalogo": catalogo, "campos": cambiados},
            )
            return actualizado

    def _validar_plazo_por_escuela(self, catalogo: str, datos: Mapping[str, Any]) -> None:
        if catalogo != "plazos" or not datos.get("escuela"):
            return
        if not self.repo.existe_plazo_general(str(datos.get("codigo") or "")):
            raise ReglaNegocioViolada(
                "Un plazo por escuela ajusta un plazo general existente: use su mismo código.",
                codigo="DATOS_INVALIDOS",
                campos={"codigo": ["No existe un plazo general con este código."]},
            )
