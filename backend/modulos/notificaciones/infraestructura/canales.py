"""Adaptadores del puerto `CanalNotificacion` (research R8).

- `CanalConsola` (T042): escribe cada notificación en el registro del proceso, sin datos
  personales (solo identificadores y el mensaje). Queda para pruebas y diagnóstico.
- `CanalSistema` (T048): guarda la notificación en el modelo `Notificacion`; es el que conecta la
  composición del núcleo. El destinatario la ve en su bandeja de notificaciones.
"""

import logging

from modulos.compartido.aplicacion.puertos import NotificacionSaliente

from .modelos import Notificacion

registro = logging.getLogger("notificaciones")


class CanalConsola:
    def enviar(self, notificacion: NotificacionSaliente) -> None:
        registro.info(
            "Notificación %s para %s (expediente %s, etapa %s): %s",
            notificacion.tipo, notificacion.destinatario_id, notificacion.expediente_id,
            notificacion.etapa_id, notificacion.mensaje,
        )


class CanalSistema:
    def enviar(self, notificacion: NotificacionSaliente) -> None:
        Notificacion.objects.create(
            destinatario_id=notificacion.destinatario_id,
            tipo=notificacion.tipo,
            mensaje=notificacion.mensaje[:500],
            expediente_id=notificacion.expediente_id,
            etapa_id=notificacion.etapa_id,
        )
