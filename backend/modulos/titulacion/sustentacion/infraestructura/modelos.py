"""Sustentación y calificaciones (data-model §4; Art. 35–45)."""

import uuid

from django.db import models


class EstadoSustentacion(models.TextChoices):
    PROGRAMADA = "PROGRAMADA", "Programada"
    SUSPENDIDA = "SUSPENDIDA", "Suspendida"
    REALIZADA = "REALIZADA", "Realizada"


class Sustentacion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(
        "expedientes.Expediente", on_delete=models.PROTECT, related_name="sustentaciones"
    )
    intento = models.PositiveSmallIntegerField()
    fecha_hora = models.DateTimeField()
    lugar = models.CharField(max_length=200)
    preside = models.ForeignKey("identidad.Usuario", on_delete=models.PROTECT)
    publicada_en = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=20, choices=EstadoSustentacion.choices)
    nota_final = models.PositiveSmallIntegerField(null=True, blank=True)
    resultado = models.CharField(max_length=30, blank=True, default="")
    con_observaciones = models.BooleanField(default=False)
    programada_en = models.DateTimeField()
    cerrada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "titulacion_sustentacion"
        constraints = [
            models.UniqueConstraint(
                fields=["expediente", "intento"], name="sustentacion_intento_unico"
            ),
            models.CheckConstraint(
                condition=models.Q(intento__gte=1, intento__lte=2), name="sustentacion_intento_1_2"
            ),
        ]

    def __str__(self) -> str:
        return f"Sustentación {self.intento} de {self.expediente_id}"


class Calificacion(models.Model):
    sustentacion = models.ForeignKey(
        Sustentacion, on_delete=models.PROTECT, related_name="calificaciones"
    )
    miembro = models.ForeignKey("titulacion.MiembroJurado", on_delete=models.PROTECT)
    nota = models.PositiveSmallIntegerField()
    registrada_en = models.DateTimeField()

    class Meta:
        db_table = "titulacion_calificacion"
        constraints = [
            models.UniqueConstraint(
                fields=["sustentacion", "miembro"], name="calificacion_por_miembro_unica"
            ),
            models.CheckConstraint(condition=models.Q(nota__lte=20), name="calificacion_nota_0_20"),
        ]

    def __str__(self) -> str:
        return f"{self.miembro_id}: {self.nota}"
