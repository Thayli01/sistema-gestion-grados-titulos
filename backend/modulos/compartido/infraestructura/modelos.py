"""Modelos del ORM del módulo compartido."""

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
