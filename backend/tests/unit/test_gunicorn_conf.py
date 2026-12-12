"""Configuración de Gunicorn por variables de entorno (research R19, T009)."""

import runpy
from pathlib import Path

import pytest

CONFIGURACION = Path(__file__).resolve().parents[2] / "config" / "gunicorn.conf.py"
VARIABLES = ("GUNICORN_WORKERS", "GUNICORN_TIMEOUT", "GUNICORN_GRACEFUL_TIMEOUT")


def cargar(monkeypatch: pytest.MonkeyPatch, **valores: str) -> dict[str, object]:
    for nombre in VARIABLES:
        monkeypatch.delenv(nombre, raising=False)
    for nombre, valor in valores.items():
        monkeypatch.setenv(nombre, valor)
    return runpy.run_path(str(CONFIGURACION))


def test_valores_por_defecto(monkeypatch: pytest.MonkeyPatch) -> None:
    conf = cargar(monkeypatch)
    assert conf["bind"] == "0.0.0.0:8000"
    assert conf["workers"] == 3
    assert conf["timeout"] == 30
    assert conf["graceful_timeout"] == 20


def test_lee_variables_de_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    conf = cargar(
        monkeypatch,
        GUNICORN_WORKERS="5",
        GUNICORN_TIMEOUT="60",
        GUNICORN_GRACEFUL_TIMEOUT="10",
    )
    assert (conf["workers"], conf["timeout"], conf["graceful_timeout"]) == (5, 60, 10)


def test_variable_vacia_usa_el_valor_por_defecto(monkeypatch: pytest.MonkeyPatch) -> None:
    assert cargar(monkeypatch, GUNICORN_WORKERS="")["workers"] == 3


@pytest.mark.parametrize("valor", ["tres", "0", "-1"])
def test_rechaza_valores_invalidos(monkeypatch: pytest.MonkeyPatch, valor: str) -> None:
    with pytest.raises(ValueError, match="GUNICORN_WORKERS"):
        cargar(monkeypatch, GUNICORN_WORKERS=valor)


def test_no_activa_el_registro_de_accesos_con_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    assert cargar(monkeypatch)["accesslog"] is None
