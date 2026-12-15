"""Comando `revisar_plazos` (T119; research R7): ejecuta la revisión dentro de la infraestructura
común de tareas (bloqueo consultivo y `EjecucionTarea`). Lo ejecuta cada hora el servicio
`programador`. No cambia ningún estado.
"""

from typing import Any

from django.core.management.base import BaseCommand

from modulos.plazos.infraestructura.tarea import ejecutar_revision


class Command(BaseCommand):
    help = "Registra alertas de plazos por vencer y vencidos y notifica; no cambia estados."

    def handle(self, *args: Any, **opciones: Any) -> None:
        ejecucion = ejecutar_revision()
        self.stdout.write(
            f"revisar_plazos: {ejecucion.estado}; alertas {ejecucion.alertas_registradas or 0}, "
            f"notificaciones {ejecucion.notificaciones_creadas or 0}."
        )
        if ejecucion.error:
            self.stderr.write(ejecucion.error)
