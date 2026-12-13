"""Adaptador `AuditorPostgres` del puerto `Auditor` (T038; research R10).

Inserta cada evento en `RegistroAuditoria` después de pasar el resumen por el filtro central.
Valida que el usuario y el expediente existan al insertar; la base no lo exige, para poder
conservar registros al restaurar (research R16). La validación de `expediente_id` se agregó con
el modelo `Expediente` (T040).
"""

from django.contrib.auth import get_user_model

from modulos.auditoria.aplicacion.filtro import filtrar_resumen
from modulos.compartido.aplicacion.puertos import EventoAuditoria

from .modelos import RegistroAuditoria


class AuditorPostgres:
    def registrar(self, evento: EventoAuditoria) -> None:
        if evento.usuario_id is not None:
            if not get_user_model().objects.filter(pk=evento.usuario_id).exists():
                raise ValueError("El usuario del registro de auditoría no existe.")
        if evento.expediente_id is not None:
            from modulos.expedientes.infraestructura.modelos import Expediente

            if not Expediente.objects.filter(pk=evento.expediente_id).exists():
                raise ValueError("El expediente del registro de auditoría no existe.")
        RegistroAuditoria.objects.create(
            usuario_id=evento.usuario_id,
            rol_activo=evento.rol_activo,
            accion=evento.accion,
            entidad=evento.entidad,
            entidad_id=evento.entidad_id,
            expediente_id=evento.expediente_id,
            resumen=filtrar_resumen(evento.resumen),
        )
