"""Composición de los casos de uso de `aplicacion/gestion.py` (cambios, retiros, originalidad)."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.compartido.aplicacion.puertos import EventoAuditoria, NotificacionSaliente
from modulos.compartido.infraestructura.fecha_fijada import obtener_reloj
from modulos.expedientes.aplicacion.puertos import Actor, DocumentoDatos
from modulos.integraciones.infraestructura.docentes import PersonalDocenteHttp
from modulos.integraciones.infraestructura.originalidad import OriginalidadHttp
from modulos.notificaciones.infraestructura.canales import CanalSistema

from ..aplicacion import gestion as g
from .repositorio_gestion import RepositorioGestionOrm


def auditar(a: Actor, accion: str, expediente_id: UUID, resumen: Mapping[str, Any]) -> None:
    AuditorPostgres().registrar(
        EventoAuditoria(
            accion=accion,
            entidad="Expediente",
            entidad_id=str(expediente_id),
            rol_activo=a.rol,
            usuario_id=a.usuario_id,
            expediente_id=expediente_id,
            resumen=dict(resumen),
        )
    )


def notificar(
    destinatarios: Sequence[UUID], tipo: str, mensaje: str, expediente_id: UUID,
    actor_id: UUID | None,
) -> None:
    canal = CanalSistema()
    for destinatario in dict.fromkeys(destinatarios):
        if destinatario != actor_id:  # quien actúa no se notifica a sí mismo
            canal.enviar(NotificacionSaliente(destinatario, tipo, mensaje, expediente_id))


def _ahora() -> datetime:
    return obtener_reloj().ahora()


def repo() -> RepositorioGestionOrm:
    return RepositorioGestionOrm()


def solicitar_cambio() -> g.SolicitarCambio:
    return g.SolicitarCambio(repo(), _ahora, auditar, notificar)


def resolucion_cambio() -> g.ResolucionCambio:
    return g.ResolucionCambio(repo(), PersonalDocenteHttp(), _ahora, notificar)


def registrar_retiro() -> g.RegistrarRetiro:
    return g.RegistrarRetiro(repo(), _ahora, auditar, notificar)


def registrar_resolucion_retiro() -> g.RegistrarResolucionRetiro:
    return g.RegistrarResolucionRetiro(repo(), _ahora, auditar, notificar)


def analizar_originalidad() -> g.AnalizarOriginalidad:
    return g.AnalizarOriginalidad(repo(), OriginalidadHttp(), _ahora)


def registrar_originalidad() -> g.RegistrarOriginalidad:
    return g.RegistrarOriginalidad(repo(), analizar_originalidad(), auditar, notificar)


class VerificadorOriginalidad:
    """Reintento genérico (`/documentos/{id}/reintentar-verificacion`) de un análisis de
    originalidad que quedó NO_DISPONIBLE (contracts/api-sistema.yaml,
    /titulacion/{id}/originalidad)."""

    def __init__(self, trabajo: str) -> None:
        self.trabajo = trabajo

    def verificar(self, documento: DocumentoDatos) -> str:
        datos = repo().documento(documento.id)
        assert datos is not None
        return analizar_originalidad().analizar(datos, self.trabajo, None)
