"""Chequeo del sistema de Django: presupuesto de conexiones a PostgreSQL (T174; research R19).

Debe cumplirse:

    BACKEND_REPLICAS × GUNICORN_WORKERS + MOCK_SERVICIOS_WORKERS + 2 (programador)
    + 5 (mantenimiento) ≤ POSTGRES_MAX_CONNECTIONS − 3 (reservadas al superusuario)

Se calcula con las variables de entorno (las mismas de `.env` que usa Docker Compose). Si se
escala con `docker compose up --scale backend=N`, `BACKEND_REPLICAS` debe valer N. El
`restaurador` no suma, porque solo corre con el resto detenido (research R16).
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from django.core.checks import CheckMessage, Warning

CONEXIONES_PROGRAMADOR = 2
CONEXIONES_MANTENIMIENTO = 5
RESERVADAS_SUPERUSUARIO = 3

POR_DEFECTO = {
    "BACKEND_REPLICAS": 1,
    "GUNICORN_WORKERS": 3,
    "MOCK_SERVICIOS_WORKERS": 2,
    "POSTGRES_MAX_CONNECTIONS": 100,
}


@dataclass(frozen=True)
class Presupuesto:
    necesarias: int
    disponibles: int

    @property
    def cumple(self) -> bool:
        return self.necesarias <= self.disponibles


def _entero(entorno: Mapping[str, str], nombre: str) -> int:
    valor = (entorno.get(nombre) or "").strip()
    if not valor:
        return POR_DEFECTO[nombre]
    try:
        return int(valor)
    except ValueError as error:
        raise ValueError(f"{nombre} debe ser un número entero.") from error


def calcular_presupuesto(entorno: Mapping[str, str]) -> Presupuesto:
    necesarias = (
        _entero(entorno, "BACKEND_REPLICAS") * _entero(entorno, "GUNICORN_WORKERS")
        + _entero(entorno, "MOCK_SERVICIOS_WORKERS")
        + CONEXIONES_PROGRAMADOR
        + CONEXIONES_MANTENIMIENTO
    )
    disponibles = _entero(entorno, "POSTGRES_MAX_CONNECTIONS") - RESERVADAS_SUPERUSUARIO
    return Presupuesto(necesarias, disponibles)


def verificar_presupuesto_conexiones(
    app_configs: Any = None, entorno: Mapping[str, str] | None = None, **kwargs: Any
) -> list[CheckMessage]:
    try:
        presupuesto = calcular_presupuesto(os.environ if entorno is None else entorno)
    except ValueError as error:
        return [Warning(str(error), id="compartido.W001")]
    if presupuesto.cumple:
        return []
    return [
        Warning(
            f"Las conexiones a PostgreSQL necesarias ({presupuesto.necesarias}) superan las "
            f"disponibles ({presupuesto.disponibles}).",
            hint=(
                "Reduzca BACKEND_REPLICAS o GUNICORN_WORKERS, o aumente "
                "POSTGRES_MAX_CONNECTIONS (research R19)."
            ),
            id="compartido.W001",
        )
    ]
