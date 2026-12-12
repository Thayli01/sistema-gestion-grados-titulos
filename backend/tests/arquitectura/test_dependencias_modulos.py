"""Dependencias permitidas entre módulos (T013; research R2, "Límites entre módulos";
Constitución, Principio I). Analiza importaciones y referencias diferidas del ORM de todos los
archivos de backend/modulos/. `demo` está fuera de modulos/ y queda exento."""

from pathlib import Path

from .analisis import MODULOS_DIR, Dependencia, dependencias_por_modulo

COMUNES = {"compartido", "identidad", "catalogos", "auditoria", "notificaciones",
           "integraciones", "expedientes", "plazos"}
PROCEDIMIENTOS = {"bachiller", "titulacion"}
ESPERADOS = COMUNES | PROCEDIMIENTOS | {"mock_servicios"}


def violaciones(dependencias: dict[str, list[Dependencia]]) -> list[str]:
    resultado = []
    for origen, lista in dependencias.items():
        for dep in lista:
            prohibida = (
                (origen in COMUNES and dep.destino in PROCEDIMIENTOS | {"mock_servicios"})
                or (origen in PROCEDIMIENTOS and dep.destino in PROCEDIMIENTOS - {origen})
                or (dep.destino == "mock_servicios" and origen != "mock_servicios")
            )
            if prohibida:
                resultado.append(f"{dep.archivo.name}:{dep.linea} {origen} → {dep.como}")
    return resultado


def test_encuentra_los_modulos_esperados() -> None:
    encontrados = set(dependencias_por_modulo(MODULOS_DIR))
    faltan = ESPERADOS - encontrados
    assert not faltan, f"No se encontraron los módulos {faltan}: la prueba pasaría en vacío."


def test_no_hay_dependencias_prohibidas_entre_modulos() -> None:
    encontradas = violaciones(dependencias_por_modulo(MODULOS_DIR))
    assert not encontradas, "Dependencias prohibidas:\n" + "\n".join(encontradas)


def test_detecta_importaciones_y_referencias_del_orm(tmp_path: Path) -> None:
    """Comprueba el propio analizador con módulos ficticios."""
    raiz = tmp_path / "modulos"
    for modulo in ("expedientes", "titulacion", "bachiller", "mock_servicios"):
        (raiz / modulo / "dominio").mkdir(parents=True)
        (raiz / modulo / "__init__.py").write_text("", encoding="utf-8")
    (raiz / "expedientes" / "a.py").write_text(
        "from modulos.titulacion.dominio import x\n"
        "y = models.ForeignKey('titulacion.Jurado')\n", encoding="utf-8")
    (raiz / "expedientes" / "dominio" / "b.py").write_text(
        "from ...bachiller import z\n", encoding="utf-8")
    (raiz / "bachiller" / "c.py").write_text(
        "import modulos.titulacion\nimport modulos.mock_servicios\n", encoding="utf-8")
    (raiz / "titulacion" / "0001_inicial.py").write_text(
        "dependencies = [('bachiller', '0001_initial')]\n", encoding="utf-8")
    encontradas = violaciones(dependencias_por_modulo(raiz))
    assert len(encontradas) == 6, encontradas
