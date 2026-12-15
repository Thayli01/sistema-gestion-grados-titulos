"""Caso de uso `RevisarPlazos` (T118; research R7).

Solo lee etapas, registra `AlertaPlazo` y crea notificaciones; **no llama a ninguna transición**
ni modifica etapas, subprocesos ni expedientes (FR-008, FR-025). Cada etapa se procesa en su propia
transacción (alerta y notificaciones juntas): un error en una no deshace las demás y se informa.
La inserción ignora los duplicados, así repetir la tarea no duplica avisos.

Destinatarios (data-model §6): el responsable de la etapa (la persona designada o quienes tienen
el rol en el ámbito del expediente), los estudiantes del expediente y, si la etapa es del jurado,
el Decano de la facultad (Art. 27). La alerta solo informa: no aplica llamada de atención
ni sanción.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from ..dominio.alertas import POR_VENCER, VENCIDO, alerta_debida
from ..dominio.calendario import CalendarioHabil

MENSAJES = {
    POR_VENCER: "El plazo de la etapa {etapa} del expediente {codigo} vence el {vence}.",
    VENCIDO: "Venció el plazo de la etapa {etapa} del expediente {codigo} ({vence}). El "
             "expediente no cambia de estado por esto.",
}


@dataclass(frozen=True)
class EtapaConPlazo:
    id: UUID
    expediente_id: UUID
    codigo_expediente: str
    nombre: str
    rol_responsable: str
    vence: datetime
    cerrada: bool


@dataclass
class Resumen:
    alertas_registradas: int = 0
    notificaciones_creadas: int = 0
    errores: list[str] | None = None


class RepositorioPlazos(Protocol):
    def etapas_con_plazo(self) -> Iterator[EtapaConPlazo]: ...

    def transaccion(self) -> AbstractContextManager[object]: ...

    def registrar_alerta(
        self, etapa: EtapaConPlazo, tipo: str, detectada_en: datetime
    ) -> UUID | None:
        """Inserta la alerta; None si ya existía (restricción de unicidad)."""
        ...

    def destinatarios(self, etapa: EtapaConPlazo) -> list[UUID]: ...

    def notificar(
        self, destinatario: UUID, alerta_id: UUID, tipo: str, mensaje: str, etapa: EtapaConPlazo
    ) -> bool:
        """Inserta la notificación; False si ya existía (destinatario, alerta)."""
        ...


class RevisarPlazos:
    def __init__(
        self,
        repo: RepositorioPlazos,
        calendario: CalendarioHabil,
        ahora: Callable[[], datetime],
        formato_fecha: Callable[[datetime], str],
    ) -> None:
        self.repo = repo
        self.calendario = calendario
        self.ahora = ahora
        self.formato_fecha = formato_fecha

    def ejecutar(self) -> Resumen:
        resumen = Resumen(errores=[])
        ahora = self.ahora()
        for etapa in self.repo.etapas_con_plazo():
            tipo = alerta_debida(etapa.vence, etapa.cerrada, ahora, self.calendario)
            if tipo is None:
                continue
            # Se cuentan solo si la transacción de la etapa se confirma: PostgreSQL puede
            # rechazarla al confirmar (p. ej. claves foráneas diferidas) y deshacerla entera.
            alertas = notificaciones = 0
            try:
                with self.repo.transaccion():
                    alerta_id = self.repo.registrar_alerta(etapa, tipo, ahora)
                    if alerta_id is None:
                        continue
                    alertas = 1
                    mensaje = MENSAJES[tipo].format(
                        etapa=etapa.nombre, codigo=etapa.codigo_expediente,
                        vence=self.formato_fecha(etapa.vence),
                    )
                    for destinatario in dict.fromkeys(self.repo.destinatarios(etapa)):
                        if self.repo.notificar(destinatario, alerta_id, tipo, mensaje, etapa):
                            notificaciones += 1
                resumen.alertas_registradas += alertas
                resumen.notificaciones_creadas += notificaciones
            except Exception as error:  # noqa: BLE001 - se informa y sigue con las demás
                assert resumen.errores is not None
                resumen.errores.append(f"Etapa {etapa.id}: {type(error).__name__}: {error}")
        return resumen
