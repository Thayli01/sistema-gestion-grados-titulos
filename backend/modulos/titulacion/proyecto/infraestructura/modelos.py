"""Proyecto de tesis y jurado revisor (T102; data-model §4)."""

import uuid

from django.db import models
from django.db.models import Q


class Enfoque(models.TextChoices):
    CUALITATIVO = "CUALITATIVO", "Cualitativo"
    CUANTITATIVO = "CUANTITATIVO", "Cuantitativo"
    MIXTO = "MIXTO", "Mixto"


class ProyectoTesis(models.Model):
    expediente = models.OneToOneField(
        "expedientes.Expediente",
        on_delete=models.PROTECT,
        primary_key=True,
        related_name="proyecto_tesis",
    )
    titulo = models.CharField(max_length=300)
    linea_investigacion = models.CharField(max_length=200)
    enfoque = models.CharField(max_length=20, choices=Enfoque.choices)
    asesor = models.ForeignKey(
        "identidad.Docente", on_delete=models.PROTECT, related_name="proyectos_asesorados"
    )
    # Constancias de las consultas a los servicios externos (research R12).
    verificacion_docente = models.JSONField(default=dict)
    verificacion_bachiller = models.JSONField(default=dict)
    coasesor = models.JSONField(null=True, blank=True)
    inscrito_en = models.DateTimeField(null=True, blank=True)
    url_repositorio = models.URLField(max_length=500, blank=True, default="")
    # Verificación de originalidad por trabajo (PROYECTO_TESIS, TESIS): porcentaje de similitud,
    # constancia del servicio y documento analizado (FR-015; Art. 21). No se califica: el
    # reglamento de originalidad no está disponible (spec, aspecto 19).
    resultado_originalidad = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "titulacion_proyecto_tesis"

    def __str__(self) -> str:
        return self.titulo


class Jurado(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.OneToOneField(
        "expedientes.Expediente", on_delete=models.PROTECT, related_name="jurado"
    )
    acto_nominacion = models.ForeignKey("expedientes.Documento", on_delete=models.PROTECT)
    nominado_en = models.DateTimeField()
    justificacion_contratados = models.TextField(blank=True, default="")

    class Meta:
        db_table = "titulacion_jurado"

    def __str__(self) -> str:
        return f"Jurado {self.expediente_id}"


class CargoJurado(models.TextChoices):
    PRESIDENTE = "PRESIDENTE", "Presidente"
    MIEMBRO = "MIEMBRO", "Miembro"


class MiembroJurado(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    jurado = models.ForeignKey(Jurado, on_delete=models.PROTECT, related_name="miembros")
    docente = models.ForeignKey("identidad.Docente", on_delete=models.PROTECT)
    cargo = models.CharField(max_length=20, choices=CargoJurado.choices)
    es_asesor = models.BooleanField(default=False)
    vigente = models.BooleanField(default=True)
    reemplaza_a = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True)
    verificacion_docente = models.JSONField(default=dict)

    class Meta:
        db_table = "titulacion_miembro_jurado"
        constraints = [
            models.UniqueConstraint(
                fields=["jurado", "docente"],
                condition=Q(vigente=True),
                name="miembro_jurado_docente_vigente_unico",
            ),
            models.UniqueConstraint(
                fields=["jurado"],
                condition=Q(vigente=True, cargo="PRESIDENTE"),
                name="jurado_un_presidente_vigente",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.cargo} {self.docente_id}"
