"""Quién tiene un rol en el ámbito de un expediente (FR-024): para notificar la llegada de una
etapa y las alertas de plazo a los responsables por rol (Decano, Comisión, Mesa de Partes…).

Una asignación vigente alcanza al expediente si es de su facultad, de su escuela o no tiene
ámbito (roles de alcance universitario, como la Unidad de Certificación, Grados y Títulos).
"""

from uuid import UUID

from django.db.models import Q

from modulos.identidad.infraestructura.modelos import AsignacionRol


class ResponsablesPorRol:
    def usuarios(
        self, rol: str, facultad_id: object | None, escuela_id: object | None
    ) -> frozenset[UUID]:
        ambito = Q(facultad__isnull=True, escuela__isnull=True)
        if facultad_id is not None:
            ambito |= Q(facultad_id=facultad_id)
        if escuela_id is not None:
            ambito |= Q(escuela_id=escuela_id)
        return frozenset(
            AsignacionRol.objects.filter(ambito, rol=rol, vigente=True, usuario__activo=True)
            .values_list("usuario_id", flat=True)
        )
