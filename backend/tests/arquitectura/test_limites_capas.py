"""dominio/ y aplicacion/ no importan Django ni DRF, a cualquier profundidad (T013; research R2;
Constitución, Principio I)."""

from pathlib import Path

from .analisis import MODULOS_DIR, carpetas_de_capa, importaciones_prohibidas

PROHIBIDOS = ("django", "rest_framework")
CAPAS = ("dominio", "aplicacion")


def test_encuentra_las_capas_de_todos_los_modulos_y_subprocesos() -> None:
    carpetas = carpetas_de_capa(MODULOS_DIR, ("dominio",))
    assert carpetas, "No se encontró ninguna carpeta dominio/: la prueba no puede pasar en vacío."
    relativas = {c.relative_to(MODULOS_DIR).as_posix() for c in carpetas}
    for esperada in ("expedientes/dominio", "titulacion/proyecto/dominio",
                     "titulacion/ejecucion/dominio", "titulacion/sustentacion/dominio",
                     "titulacion/tramite_titulo/dominio"):
        assert esperada in relativas, f"Falta {esperada}"


def test_dominio_y_aplicacion_no_importan_django_ni_drf() -> None:
    carpetas = carpetas_de_capa(MODULOS_DIR, CAPAS)
    violaciones = importaciones_prohibidas(carpetas, MODULOS_DIR.parent, PROHIBIDOS)
    assert not violaciones, "Importaciones prohibidas:\n" + "\n".join(violaciones)


def test_detecta_importaciones_prohibidas_a_cualquier_profundidad(tmp_path: Path) -> None:
    """Comprueba el propio analizador con un árbol ficticio."""
    profunda = tmp_path / "modulos" / "x" / "sub" / "dominio" / "interno"
    profunda.mkdir(parents=True)
    (profunda / "a.py").write_text("from django.db import models\n", encoding="utf-8")
    (tmp_path / "modulos" / "x" / "aplicacion").mkdir()
    (tmp_path / "modulos" / "x" / "aplicacion" / "b.py").write_text(
        "import rest_framework.views\nimport json\n", encoding="utf-8"
    )
    carpetas = carpetas_de_capa(tmp_path / "modulos", CAPAS)
    violaciones = importaciones_prohibidas(carpetas, tmp_path, PROHIBIDOS)
    assert len(violaciones) == 2
