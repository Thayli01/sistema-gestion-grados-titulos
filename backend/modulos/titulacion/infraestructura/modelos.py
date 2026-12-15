"""Solicitudes de cambio y retiros de integrante (T102; data-model §4; FR-022; Art. 18, 23, 33).

Ninguno de estos registros cambia por sí mismo estados, integrantes ni subprocesos:
- `SolicitudCambio` solo se aplica cuando se registra la decisión RESOLUCION_CAMBIO con su acto
  resolutivo (`decision` es única: una decisión no resuelve dos solicitudes; research R19).
- `RetiroIntegrante` solo registra el hecho y, después, el documento de la resolución de la
  Facultad; el sistema no decide la continuidad (spec, casos límite).
"""

import uuid

from django.db import models
from django.db.models import Q


class TipoCambio(models.TextChoices):
    ASESOR = "ASESOR", "Cambio de asesor"
    MIEMBRO_JURADO = "MIEMBRO_JURADO", "Cambio de miembro del jurado"


class EstadoSolicitudCambio(models.TextChoices):
    PENDIENTE = "PENDIENTE", "Pendiente"
    RESUELTA_FAVORABLE = "RESUELTA_FAVORABLE", "Resuelta favorablemente"
    RESUELTA_DESFAVORABLE = "RESUELTA_DESFAVORABLE", "Resuelta desfavorablemente"


class SolicitudCambio(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(
        "expedientes.Expediente", on_delete=models.PROTECT, related_name="solicitudes_cambio"
    )
    tipo = models.CharField(max_length=20, choices=TipoCambio.choices)
    # Miembro del jurado cuyo cambio se pide (solo MIEMBRO_JURADO).
    miembro = models.ForeignKey(
        "titulacion.MiembroJurado", on_delete=models.PROTECT, null=True, blank=True
    )
    solicitante = models.ForeignKey(
        "identidad.Usuario", on_delete=models.PROTECT, related_name="+"
    )
    rol_solicitante = models.CharField(max_length=30)
    justificacion = models.TextField()
    estado = models.CharField(
        max_length=30, choices=EstadoSolicitudCambio.choices, default="PENDIENTE"
    )
    creada_en = models.DateTimeField()
    resolucion = models.ForeignKey(
        "expedientes.Documento", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    decision = models.OneToOneField(
        "expedientes.Decision", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # Docente designado por el acto resolutivo (solo si fue favorable).
    reemplazo = models.ForeignKey(
        "identidad.Docente", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    resuelta_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "titulacion_solicitud_cambio"
        ordering = ["creada_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["expediente", "tipo"],
                condition=Q(estado="PENDIENTE", tipo="ASESOR"),
                name="solicitud_cambio_asesor_pendiente_unica",
            ),
            models.UniqueConstraint(
                fields=["expediente", "miembro"],
                condition=Q(estado="PENDIENTE", tipo="MIEMBRO_JURADO"),
                name="solicitud_cambio_miembro_pendiente_unica",
            ),
            models.CheckConstraint(
                condition=Q(tipo="ASESOR", miembro__isnull=True)
                | Q(tipo="MIEMBRO_JURADO", miembro__isnull=False),
                name="solicitud_cambio_miembro_segun_tipo",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tipo} {self.expediente_id} ({self.estado})"


class EstadoRetiro(models.TextChoices):
    PENDIENTE_RESOLUCION = "PENDIENTE_RESOLUCION", "Pendiente de resolución de la Facultad"
    RESOLUCION_REGISTRADA = "RESOLUCION_REGISTRADA", "Resolución registrada"


class RetiroIntegrante(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(
        "expedientes.Expediente", on_delete=models.PROTECT, related_name="retiros"
    )
    integrante = models.ForeignKey("expedientes.IntegranteExpediente", on_delete=models.PROTECT)
    motivo = models.TextField()
    sustento = models.ForeignKey(
        "expedientes.Documento", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    registrado_por = models.ForeignKey(
        "identidad.Usuario", on_delete=models.PROTECT, related_name="+"
    )
    rol_activo = models.CharField(max_length=30)
    registrado_en = models.DateTimeField()
    estado = models.CharField(
        max_length=30, choices=EstadoRetiro.choices, default="PENDIENTE_RESOLUCION"
    )
    resolucion = models.ForeignKey(
        "expedientes.Documento", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    resolucion_registrada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "titulacion_retiro_integrante"
        ordering = ["registrado_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["integrante"],
                condition=Q(estado="PENDIENTE_RESOLUCION"),
                name="retiro_pendiente_unico_por_integrante",
            ),
        ]

    def __str__(self) -> str:
        return f"Retiro {self.integrante_id} ({self.estado})"
