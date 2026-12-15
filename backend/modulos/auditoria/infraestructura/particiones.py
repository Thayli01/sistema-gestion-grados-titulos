"""Particiones anuales de la auditoría (research R10; decisión del 2026-12-13, alternativa B).

El `migrador`, con el rol propietario, prepara en cada despliegue la partición del año actual y
la del siguiente con `auditoria_crear_particion_anual` (migración 0002). El `programador` solo
comprobará que existan (`particiones_faltantes`), sin crear nada: no recibe la clave del
propietario.

Nunca se mueven ni se borran registros. Si la partición por defecto ya tiene filas de un año, ese
año no puede tener partición propia (PostgreSQL rechazaría crearla): se informa y sus registros
siguen en la partición por defecto.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

# Serializa dos `migrador` simultáneos (bloqueo consultivo de transacción).
_BLOQUEO = 7_310_001


class Resultado(StrEnum):
    CREADA = "CREADA"
    EXISTENTE = "EXISTENTE"
    OMITIDA_CON_REGISTROS_POR_DEFECTO = "OMITIDA_CON_REGISTROS_POR_DEFECTO"


@dataclass(frozen=True)
class EstadoParticion:
    anio: int
    nombre: str
    resultado: Resultado


def nombre_particion(anio: int) -> str:
    return f"auditoria_registro_{anio}"


def _existe(cursor: Any, anio: int) -> bool:
    cursor.execute("SELECT to_regclass(%s) IS NOT NULL", [nombre_particion(anio)])
    return bool(cursor.fetchone()[0])


def _hay_registros_por_defecto(cursor: Any, anio: int) -> bool:
    cursor.execute(
        "SELECT EXISTS (SELECT 1 FROM auditoria_registro_resto "
        "WHERE fecha_hora >= make_timestamptz(%s, 1, 1, 0, 0, 0, 'America/Lima') "
        "AND fecha_hora < make_timestamptz(%s, 1, 1, 0, 0, 0, 'America/Lima'))",
        [anio, anio + 1],
    )
    return bool(cursor.fetchone()[0])


def preparar_particion(cursor: Any, anio: int) -> EstadoParticion:
    """Crea la partición del año si falta y es posible. Debe llamarse dentro de una transacción
    con el rol propietario."""
    nombre = nombre_particion(anio)
    cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_BLOQUEO])
    if _existe(cursor, anio):
        return EstadoParticion(anio, nombre, Resultado.EXISTENTE)
    if _hay_registros_por_defecto(cursor, anio):
        return EstadoParticion(anio, nombre, Resultado.OMITIDA_CON_REGISTROS_POR_DEFECTO)
    cursor.execute("SELECT auditoria_crear_particion_anual(%s)", [anio])
    return EstadoParticion(anio, nombre, Resultado.CREADA)


def particiones_faltantes(cursor: Any, anios: list[int]) -> list[int]:
    """Años sin partición propia. Solo lee el catálogo; no necesita privilegios sobre la tabla."""
    return [anio for anio in anios if not _existe(cursor, anio)]
