"""Configuración de conexiones y presupuesto (T171; research R19)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command

from modulos.compartido.infraestructura.verificaciones import (
    calcular_presupuesto,
    verificar_presupuesto_conexiones,
)

BACKEND = Path(__file__).resolve().parents[3]
ENV_EJEMPLO = BACKEND.parent / ".env.example"


def leer_base(entorno: dict[str, str]) -> dict:
    """Carga config.settings.desarrollo en un proceso aparte con las variables indicadas."""
    codigo = (
        "import json; from config.settings import desarrollo as s;"
        "print(json.dumps({'max_age': s.DATABASES['default']['CONN_MAX_AGE'],"
        "'health': s.DATABASES['default']['CONN_HEALTH_CHECKS'],"
        "'lock': s.DB_LOCK_TIMEOUT}))"
    )
    base = {k: v for k, v in os.environ.items() if k in {"PATH", "SYSTEMROOT", "TEMP", "TMP"}}
    resultado = subprocess.run(
        [sys.executable, "-c", codigo], cwd=BACKEND, env={**base, "SECRET_KEY": "x", **entorno},
        capture_output=True, text=True, timeout=60, check=True,
    )
    return json.loads(resultado.stdout)


def test_valores_por_defecto() -> None:
    assert leer_base({}) == {"max_age": 60, "health": True, "lock": 5}


def test_valores_desde_variables_de_entorno() -> None:
    valores = leer_base({"DB_CONN_MAX_AGE": "30", "DB_LOCK_TIMEOUT": "2"})
    assert valores == {"max_age": 30, "health": True, "lock": 2}


def test_en_pruebas_sin_conexiones_persistentes() -> None:
    assert settings.DATABASES["default"]["CONN_MAX_AGE"] == 0
    assert settings.DATABASES["default"]["CONN_HEALTH_CHECKS"] is True


def test_sesiones_en_base_de_datos() -> None:
    assert settings.SESSION_ENGINE == "django.contrib.sessions.backends.db"


def test_formula_del_presupuesto() -> None:
    # Ejemplo de research R19: 3 × 3 + 2 + 2 + 5 = 18 frente a 97 disponibles.
    presupuesto = calcular_presupuesto({
        "BACKEND_REPLICAS": "3", "GUNICORN_WORKERS": "3", "MOCK_SERVICIOS_WORKERS": "2",
        "POSTGRES_MAX_CONNECTIONS": "100",
    })
    assert (presupuesto.necesarias, presupuesto.disponibles) == (18, 97)
    assert presupuesto.cumple


def test_limite_exacto_cumple_y_uno_mas_advierte() -> None:
    # 10 × 8 + 2 + 2 + 5 = 89 ≤ 92 − 3 = 89
    entorno = {"BACKEND_REPLICAS": "10", "GUNICORN_WORKERS": "8",
               "MOCK_SERVICIOS_WORKERS": "2", "POSTGRES_MAX_CONNECTIONS": "92"}
    assert verificar_presupuesto_conexiones(entorno=entorno) == []
    entorno["POSTGRES_MAX_CONNECTIONS"] = "91"
    [aviso] = verificar_presupuesto_conexiones(entorno=entorno)
    assert aviso.id == "compartido.W001"
    assert "(89)" in aviso.msg and "(88)" in aviso.msg


def test_valor_no_numerico_advierte() -> None:
    [aviso] = verificar_presupuesto_conexiones(entorno={"GUNICORN_WORKERS": "muchos"})
    assert aviso.id == "compartido.W001"


def test_el_chequeo_esta_inscrito_en_manage_py_check(monkeypatch) -> None:
    monkeypatch.setenv("BACKEND_REPLICAS", "40")
    monkeypatch.setenv("GUNICORN_WORKERS", "3")
    monkeypatch.setenv("POSTGRES_MAX_CONNECTIONS", "100")
    with pytest.raises(Exception, match="compartido.W001"):
        call_command("check", fail_level="WARNING")


@pytest.mark.skipif(not ENV_EJEMPLO.exists(), reason=".env.example no está en la imagen")
def test_los_valores_de_env_example_cumplen_el_presupuesto() -> None:
    entorno = {}
    for linea in ENV_EJEMPLO.read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            clave, valor = linea.split("=", 1)
            entorno[clave.strip()] = valor.strip()
    assert verificar_presupuesto_conexiones(entorno=entorno) == []
    assert entorno["DB_CONN_MAX_AGE"] == "60" and entorno["DB_LOCK_TIMEOUT"] == "5"
