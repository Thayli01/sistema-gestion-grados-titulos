"""Modelos del ORM de plazos (data-model §6; T117)."""

import uuid

from django.db import models
from django.db.models import Q

from modulos.compartido.infraestructura.modelos import EjecucionTarea
from modulos.expedientes.infraestructura.modelos import Etapa, Subproceso


class AlertaPlazo(models.Model):
    """Alerta registrada por `revisar_plazos`. Solo se inserta; no modifica ninguna otra entidad
    (research R7). `tipo` se guarda como texto: POR_VENCER, VENCIDO o los inscritos."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    etapa = models.ForeignKey(
        Etapa, on_delete=models.PROTECT, null=True, blank=True, related_name="alertas"
    )
    subproceso = models.ForeignKey(
        Subproceso, on_delete=models.PROTECT, null=True, blank=True, related_name="alertas"
    )
    tipo = models.CharField(max_length=40)
    vence = models.DateTimeField()
    detectada_en = models.DateTimeField()
    ejecucion = models.ForeignKey(EjecucionTarea, on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "plazos_alerta"
        constraints = [
            models.UniqueConstraint(
                fields=["etapa", "tipo"], condition=Q(etapa__isnull=False),
                name="alerta_unica_por_etapa",
            ),
            models.UniqueConstraint(
                fields=["subproceso", "tipo"], condition=Q(etapa__isnull=True),
                name="alerta_unica_por_subproceso",
            ),
            models.CheckConstraint(
                condition=Q(etapa__isnull=False) | Q(subproceso__isnull=False),
                name="alerta_con_etapa_o_subproceso",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tipo} {self.vence:%Y-%m-%d}"
