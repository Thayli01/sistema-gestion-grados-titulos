"""Modelos del ORM de notificaciones (data-model §6; T048, T117)."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from modulos.expedientes.infraestructura.modelos import Etapa, Expediente
from modulos.plazos.infraestructura.modelos import AlertaPlazo


class Notificacion(models.Model):
    """Notificación dentro del sistema (research R8). `tipo` se guarda como texto: ETAPA_ASIGNADA,
    OBSERVACION, POR_VENCER, VENCIDO, DECISION o los inscritos por el procedimiento."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="notificaciones"
    )
    expediente = models.ForeignKey(
        Expediente, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    etapa = models.ForeignKey(
        Etapa, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    alerta = models.ForeignKey(
        AlertaPlazo, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    tipo = models.CharField(max_length=40)
    mensaje = models.CharField(max_length=500)
    creada_en = models.DateTimeField(default=timezone.now)
    leida_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "notificaciones_notificacion"
        ordering = ["-creada_en"]
        indexes = [
            models.Index(fields=["destinatario", "-creada_en"], name="notificacion_bandeja"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["destinatario", "alerta"], condition=Q(alerta__isnull=False),
                name="notificacion_unica_por_alerta",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tipo} → {self.destinatario_id}"
