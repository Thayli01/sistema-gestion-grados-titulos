"""Puertos comunes (T024; research R2, R8, R9).

Los casos de uso dependen de estos protocolos, nunca de Django: los adaptadores viven en
`compartido/infraestructura/` y en los módulos que los implementan.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, BinaryIO, Protocol
from uuid import UUID


class Reloj(Protocol):
    """Fecha y hora actuales, con zona horaria. En desarrollo puede fijarse (quickstart)."""

    def ahora(self) -> datetime: ...


@dataclass(frozen=True)
class EventoAuditoria:
    """Un registro de auditoría (research R10). Nunca incluye direcciones IP, contraseñas,
    tokens, identificadores de sesión ni contenido de documentos."""

    accion: str
    entidad: str
    entidad_id: str
    rol_activo: str
    usuario_id: UUID | None = None
    expediente_id: UUID | None = None
    resumen: Mapping[str, Any] = field(default_factory=dict)


class Auditor(Protocol):
    def registrar(self, evento: EventoAuditoria) -> None: ...


@dataclass(frozen=True)
class ArchivoGuardado:
    ruta: str
    sha256: str
    tamano: int
    tipo_contenido: str


class AlmacenDocumentos(Protocol):
    """Documentos de los expedientes (research R9): nunca se borran ni se sobrescriben."""

    def guardar(self, contenido: BinaryIO, nombre_original: str) -> ArchivoGuardado: ...

    def abrir(self, ruta: str) -> BinaryIO: ...

    def existe(self, ruta: str) -> bool: ...

    def generar_enlace_temporal(self, ruta: str, segundos: int = 60) -> str | None:
        """URL firmada de corta duración, o None si el adaptador solo sirve archivos por el
        endpoint autorizado de la API (almacenamiento local)."""
        ...


@dataclass(frozen=True)
class NotificacionSaliente:
    destinatario_id: UUID
    tipo: str
    mensaje: str
    expediente_id: UUID | None = None
    etapa_id: UUID | None = None


class CanalNotificacion(Protocol):
    def enviar(self, notificacion: NotificacionSaliente) -> None: ...
