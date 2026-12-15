"""Modelos del ORM del módulo compartido."""

import uuid

from django.db import models
from django.db.models import Q


class FechaFijada(models.Model):
    """Fecha del sistema fijada en desarrollo (data-model §6; T051).

    Una sola fila (id = 1). Se guarda en la base para que todas las réplicas del backend y el
    `programador` usen la misma fecha (research R19). Fuera de desarrollo no se consulta.
    """

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    fecha_hora = models.DateTimeField()
    fijada_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "compartido_fecha_fijada"
        constraints = [models.CheckConstraint(condition=Q(id=1), name="fecha_fijada_una_fila")]

    def __str__(self) -> str:
        return self.fecha_hora.isoformat()


class EjecucionTarea(models.Model):
    """Ejecución de una tarea periódica (data-model §6; research R7, R16; T166)."""

    class Tarea(models.TextChoices):
        REVISAR_PLAZOS = "REVISAR_PLAZOS"
        RESPALDAR = "RESPALDAR"
        RESTAURAR = "RESTAURAR"

    class Estado(models.TextChoices):
        EN_CURSO = "EN_CURSO"
        EXITOSA = "EXITOSA"
        FALLIDA = "FALLIDA"
        OMITIDA_EN_CURSO = "OMITIDA_EN_CURSO"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tarea = models.CharField(max_length=20, choices=Tarea.choices)
    inicio = models.DateTimeField()
    fin = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=20, choices=Estado.choices)
    alertas_registradas = models.PositiveIntegerField(null=True, blank=True)
    notificaciones_creadas = models.PositiveIntegerField(null=True, blank=True)
    detalle = models.JSONField(null=True, blank=True)
    error = models.TextField(blank=True, default="")

    class Meta:
        db_table = "compartido_ejecucion_tarea"
        indexes = [models.Index(fields=["tarea", "-inicio"], name="ejecucion_tarea_ultima")]

    def __str__(self) -> str:
        return f"{self.tarea} {self.estado} {self.inicio:%Y-%m-%d %H:%M}"
