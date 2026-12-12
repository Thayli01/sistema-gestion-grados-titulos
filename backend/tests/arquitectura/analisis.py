"""Análisis estático de importaciones para las pruebas de arquitectura (T013; research R2)."""

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

MODULOS_DIR = Path(__file__).resolve().parents[2] / "modulos"


@dataclass(frozen=True)
class Dependencia:
    archivo: Path
    linea: int
    destino: str  # módulo de primer nivel referido
    como: str  # texto de la importación o referencia


def archivos_python(raiz: Path) -> Iterator[Path]:
    for ruta in sorted(raiz.rglob("*.py")):
        if "__pycache__" not in ruta.parts:
            yield ruta


def _paquete(archivo: Path, raiz_proyecto: Path) -> list[str]:
    partes = list(archivo.relative_to(raiz_proyecto).with_suffix("").parts)
    return partes[:-1] if partes[-1] != "__init__" else partes[:-1]


def importaciones(archivo: Path, raiz_proyecto: Path) -> Iterator[tuple[int, str]]:
    """Nombres absolutos importados por el archivo, resolviendo las importaciones relativas."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
    paquete = _paquete(archivo, raiz_proyecto)
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            for alias in nodo.names:
                yield nodo.lineno, alias.name
        elif isinstance(nodo, ast.ImportFrom):
            if nodo.level:
                base = paquete[: len(paquete) - (nodo.level - 1)] if nodo.level > 1 else paquete
                nombre = ".".join([*base, nodo.module] if nodo.module else base)
            else:
                nombre = nodo.module or ""
            yield nodo.lineno, nombre
            for alias in nodo.names:
                yield nodo.lineno, f"{nombre}.{alias.name}"


def referencias_orm(archivo: Path, etiquetas: set[str]) -> Iterator[tuple[int, str, str]]:
    """Referencias diferidas del ORM ("etiqueta.Modelo") y dependencias de migraciones
    (("etiqueta", "0001_...")) hacia otras aplicaciones."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=str(archivo))
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
            partes = nodo.value.split(".")
            if len(partes) == 2 and partes[0] in etiquetas and partes[1].isidentifier():
                yield nodo.lineno, partes[0], nodo.value
        elif isinstance(nodo, ast.Tuple) and len(nodo.elts) == 2:
            primero = nodo.elts[0]
            if (isinstance(primero, ast.Constant) and isinstance(primero.value, str)
                    and primero.value in etiquetas):
                yield nodo.lineno, primero.value, f"({primero.value!r}, ...)"


def dependencias_por_modulo(modulos_dir: Path) -> dict[str, list[Dependencia]]:
    raiz_proyecto = modulos_dir.parent
    nombres = {d.name for d in modulos_dir.iterdir() if d.is_dir() and d.name != "__pycache__"}
    resultado: dict[str, list[Dependencia]] = {nombre: [] for nombre in nombres}
    vistas: set[tuple[Path, int, str]] = set()  # una sola dependencia por línea y destino

    def agregar(origen: str, dep: Dependencia) -> None:
        clave = (dep.archivo, dep.linea, dep.destino)
        if clave not in vistas:
            vistas.add(clave)
            resultado[origen].append(dep)

    for archivo in archivos_python(modulos_dir):
        relativa = archivo.relative_to(modulos_dir).parts
        if len(relativa) < 2:
            continue
        propio = relativa[0]
        for linea, nombre in importaciones(archivo, raiz_proyecto):
            partes = nombre.split(".")
            if len(partes) >= 2 and partes[0] == "modulos" and partes[1] != propio:
                agregar(propio, Dependencia(archivo, linea, partes[1], nombre))
        for linea, destino, texto in referencias_orm(archivo, nombres - {propio}):
            agregar(propio, Dependencia(archivo, linea, destino, texto))
    return resultado


def carpetas_de_capa(modulos_dir: Path, capas: tuple[str, ...]) -> list[Path]:
    return sorted(
        d for d in modulos_dir.rglob("*")
        if d.is_dir() and d.name in capas and "__pycache__" not in d.parts
    )


def importaciones_prohibidas(
    carpetas: list[Path], raiz_proyecto: Path, prohibidos: tuple[str, ...]
) -> list[str]:
    violaciones: dict[tuple[Path, int], str] = {}  # una por línea
    for carpeta in carpetas:
        for archivo in archivos_python(carpeta):
            for linea, nombre in importaciones(archivo, raiz_proyecto):
                if nombre.split(".")[0] in prohibidos and (archivo, linea) not in violaciones:
                    relativa = archivo.relative_to(raiz_proyecto)
                    violaciones[(archivo, linea)] = f"{relativa}:{linea} importa {nombre}"
    return list(violaciones.values())
