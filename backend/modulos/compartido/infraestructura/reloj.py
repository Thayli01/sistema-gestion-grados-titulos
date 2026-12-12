"""Adaptadores del puerto `Reloj` (T025).

`RelojFijable` recibe la función que devuelve la fecha fijada; no la guarda en memoria ni en
archivos, para que todas las réplicas usen la misma (research R19). T051 le conecta la lectura
desde la base de datos.
"""

from collections.abc import Callable
from datetime import datetime

from django.utils import timezone


class RelojSistema:
    def ahora(self) -> datetime:
        return timezone.now()


class RelojFijable:
    def __init__(
        self,
        leer_fecha_fijada: Callable[[], datetime | None],
        respaldo: RelojSistema | None = None,
    ) -> None:
        self._leer_fecha_fijada = leer_fecha_fijada
        self._respaldo = respaldo or RelojSistema()

    def ahora(self) -> datetime:
        fijada = self._leer_fecha_fijada()
        return fijada if fijada is not None else self._respaldo.ahora()
