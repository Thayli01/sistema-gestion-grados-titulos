"""Infraestructura común de tareas periódicas (T166; research R7).

`ejecutar_tarea` toma un bloqueo consultivo de PostgreSQL con una clave fija por tarea; si otra
ejecución lo tiene, registra OMITIDA_EN_CURSO y termina. El bloqueo es de sesión: se libera al
terminar o al cerrarse la conexión, así una ejecución interrumpida no lo deja tomado. Cada
ejecución queda en `EjecucionTarea` (EXITOSA o FALLIDA, con sus contadores y el error).
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from django.db import connection

from .fecha_fijada import obtener_reloj
from .modelos import EjecucionTarea

# Claves fijas del bloqueo consultivo, una por tarea.
CLAVES = {
    EjecucionTarea.Tarea.REVISAR_PLAZOS: 70_001,
    EjecucionTarea.Tarea.RESPALDAR: 70_002,
    EjecucionTarea.Tarea.RESTAURAR: 70_003,
}
# Umbral de advertencia de la última ejecución exitosa, en horas (data-model §6).
UMBRAL_HORAS = {EjecucionTarea.Tarea.REVISAR_PLAZOS: 3}


@dataclass
class ResultadoTarea:
    alertas_registradas: int = 0
    notificaciones_creadas: int = 0
    errores: list[str] = field(default_factory=list)
    detalle: dict[str, Any] | None = None


def ejecutar_tarea(
    tarea: str, cuerpo: Callable[[EjecucionTarea], ResultadoTarea]
) -> EjecucionTarea:
    reloj = obtener_reloj()
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [CLAVES[EjecucionTarea.Tarea(tarea)]])
        tomado = bool(cursor.fetchone()[0])
    if not tomado:
        ahora = reloj.ahora()
        return EjecucionTarea.objects.create(
            tarea=tarea, inicio=ahora, fin=ahora,
            estado=EjecucionTarea.Estado.OMITIDA_EN_CURSO,
        )
    ejecucion = EjecucionTarea.objects.create(
        tarea=tarea, inicio=reloj.ahora(), estado=EjecucionTarea.Estado.EN_CURSO
    )
    try:
        resultado = cuerpo(ejecucion)
        ejecucion.estado = (
            EjecucionTarea.Estado.FALLIDA if resultado.errores else EjecucionTarea.Estado.EXITOSA
        )
        ejecucion.alertas_registradas = resultado.alertas_registradas
        ejecucion.notificaciones_creadas = resultado.notificaciones_creadas
        ejecucion.detalle = resultado.detalle
        ejecucion.error = "\n".join(resultado.errores)[:4000]
    except Exception as error:  # noqa: BLE001 - queda registrado en la ejecución
        ejecucion.estado = EjecucionTarea.Estado.FALLIDA
        ejecucion.error = f"{type(error).__name__}: {error}"[:4000]
    finally:
        ejecucion.fin = reloj.ahora()
        ejecucion.save()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_unlock(%s)", [CLAVES[EjecucionTarea.Tarea(tarea)]]
            )
    return ejecucion
