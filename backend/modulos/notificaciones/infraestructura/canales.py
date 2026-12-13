"""Adaptadores del puerto `CanalNotificacion` (research R8).

`CanalConsola` (T042): escribe cada notificación en el registro del proceso. Es el adaptador que
usa el núcleo de expedientes hasta la fase de integraciones, donde T048 agrega en este archivo
el adaptador que guarda la notificación en el modelo `Notificacion` y lo conecta en su lugar,
sin cambiar los casos de uso. No escribe datos personales: solo identificadores y el mensaje.
"""

import logging

from modulos.compartido.aplicacion.puertos import NotificacionSaliente

registro = logging.getLogger("notificaciones")


class CanalConsola:
    def enviar(self, notificacion: NotificacionSaliente) -> None:
        registro.info(
            "Notificación %s para %s (expediente %s, etapa %s): %s",
            notificacion.tipo, notificacion.destinatario_id, notificacion.expediente_id,
            notificacion.etapa_id, notificacion.mensaje,
        )
