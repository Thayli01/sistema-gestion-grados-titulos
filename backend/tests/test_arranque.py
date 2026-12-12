"""Verificaciones del esqueleto (Setup, T004 y T005).

- La API cuelga de /api/v1/ y la documentación /api/docs/ solo existe con ENTORNO=desarrollo
  (research R15).
- Cada entorno fija su propio ENTORNO: producción nunca hereda el de desarrollo.
- Producción no arranca sin sus secretos (Constitución: credenciales por variables de entorno).
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import Resolver404, resolve

BACKEND = Path(__file__).resolve().parent.parent


def _ejecutar(codigo: str, entorno: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Ejecuta código Python en un proceso aparte, con un entorno controlado."""
    base = {k: v for k, v in os.environ.items() if k in {"PATH", "SYSTEMROOT", "TEMP", "TMP"}}
    return subprocess.run(
        [sys.executable, "-c", codigo],
        cwd=BACKEND,
        env={**base, **entorno},
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_el_entorno_de_pruebas_no_publica_la_documentacion() -> None:
    assert settings.ENTORNO == "pruebas"
    with pytest.raises(Resolver404):
        resolve("/api/docs/")


def test_desarrollo_publica_la_documentacion_de_la_api() -> None:
    resultado = _ejecutar(
        "import django; django.setup();"
        "from django.urls import resolve;"
        "print(resolve('/api/docs/').url_name)",
        {"DJANGO_SETTINGS_MODULE": "config.settings.desarrollo", "SECRET_KEY": "x"},
    )
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout.strip() == "docs-api"


def test_produccion_no_publica_la_documentacion_aunque_ENTORNO_diga_desarrollo() -> None:
    resultado = _ejecutar(
        "import django; django.setup();"
        "from django.conf import settings; from django.urls import resolve, Resolver404\n"
        "try:\n    resolve('/api/docs/'); print('publicada')\n"
        "except Resolver404:\n    print(settings.ENTORNO)",
        {
            "DJANGO_SETTINGS_MODULE": "config.settings.produccion",
            "ENTORNO": "desarrollo",
            "SECRET_KEY": "x",
            "DB_CONEXION": "propietario",
            "POSTGRES_PASSWORD": "x",
            "DOCUMENTOS_DIR": "/datos/documentos",
        },
    )
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout.strip() == "produccion"


@pytest.mark.parametrize("vacia", [False, True], ids=["ausente", "vacia"])
@pytest.mark.parametrize(
    "falta", ["SECRET_KEY", "DB_CONEXION", "POSTGRES_PASSWORD", "DOCUMENTOS_DIR"]
)
def test_produccion_no_arranca_sin_sus_secretos(falta: str, vacia: bool) -> None:
    """Sin secretos ni almacenamiento persistente de documentos, produccion no arranca (T027)."""
    entorno = {
        "DJANGO_SETTINGS_MODULE": "config.settings.produccion",
        "SECRET_KEY": "x",
        "DB_CONEXION": "propietario",
        "POSTGRES_PASSWORD": "x",
        "DOCUMENTOS_DIR": "/datos/documentos",
    }
    if vacia:
        entorno[falta] = ""
    else:
        del entorno[falta]
    resultado = _ejecutar("import django; django.setup()", entorno)
    assert resultado.returncode != 0
    assert "ImproperlyConfigured" in resultado.stderr
    assert falta in resultado.stderr


def test_produccion_con_s3_exige_el_bucket() -> None:
    resultado = _ejecutar(
        "import django; django.setup()",
        {
            "DJANGO_SETTINGS_MODULE": "config.settings.produccion",
            "SECRET_KEY": "x",
            "DB_CONEXION": "propietario",
            "POSTGRES_PASSWORD": "x",
            "STORAGE_BACKEND": "s3",
        },
    )
    assert resultado.returncode != 0
    assert "S3_BUCKET" in resultado.stderr


PRODUCCION_APLICACION = {
    "DJANGO_SETTINGS_MODULE": "config.settings.produccion",
    "SECRET_KEY": "x",
    "DB_CONEXION": "aplicacion",
    "POSTGRES_USER": "propietario_ficticio",
    "POSTGRES_APP_USER": "app_ficticia",
    "POSTGRES_APP_PASSWORD": "clave-ficticia",
    "DOCUMENTOS_DIR": "/datos/documentos",
}


def test_las_replicas_se_conectan_con_el_rol_de_la_aplicacion() -> None:
    """Sin la clave del propietario: las réplicas solo reciben la del rol de la aplicación."""
    resultado = _ejecutar(
        "import django; django.setup(); from django.conf import settings;"
        "d = settings.DATABASES['default']; print(d['USER'], d['PASSWORD'])",
        PRODUCCION_APLICACION,
    )
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout.split() == ["app_ficticia", "clave-ficticia"]


@pytest.mark.parametrize("falta", ["POSTGRES_APP_USER", "POSTGRES_APP_PASSWORD"])
def test_rol_de_la_aplicacion_exige_usuario_y_clave(falta: str) -> None:
    entorno = {**PRODUCCION_APLICACION, falta: ""}
    resultado = _ejecutar("import django; django.setup()", entorno)
    assert resultado.returncode != 0
    assert "POSTGRES_APP" in resultado.stderr


def test_db_conexion_invalida() -> None:
    resultado = _ejecutar(
        "import django; django.setup()", {**PRODUCCION_APLICACION, "DB_CONEXION": "otro"}
    )
    assert resultado.returncode != 0
    assert "DB_CONEXION" in resultado.stderr
