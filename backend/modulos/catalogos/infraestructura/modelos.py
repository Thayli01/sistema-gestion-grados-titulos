"""Modelos del ORM de los catálogos (data-model §2; T029).

`catalogos` usa capas ligeras (research R2): estos modelos son la definición de los catálogos.
"""

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Procedimiento(models.TextChoices):
    """Solo dos procedimientos institucionales (FR-001, research R18)."""

    BACHILLER = "BACHILLER", "Grado académico de bachiller"
    TITULACION_TESIS = "TITULACION_TESIS", "Título profesional mediante tesis"


class SubprocesoTitulacion(models.TextChoices):
    """Subprocesos de TITULACION_TESIS (data-model §2). Validación de Django, no de la base.

    PENDIENTE (vocabulario extensible, research R2): no se ha decidido si estos valores deben ser
    tipos inscritos por cada procedimiento. No se resuelve por suposición.
    """

    PROYECTO = "PROYECTO", "Proyecto de tesis"
    EJECUCION = "EJECUCION", "Ejecución e informe final"
    SUSTENTACION = "SUSTENTACION", "Sustentación"
    TRAMITE_TITULO = "TRAMITE_TITULO", "Trámite del título"


class TipoDato(models.TextChoices):
    ARCHIVO_PDF = "ARCHIVO_PDF", "Archivo PDF"
    ARCHIVO_IMAGEN = "ARCHIVO_IMAGEN", "Archivo de imagen"
    DATO = "DATO", "Dato"
    VERIFICACION_EXTERNA = "VERIFICACION_EXTERNA", "Verificación externa"


class UnidadPlazo(models.TextChoices):
    DIAS_HABILES = "DIAS_HABILES", "Días hábiles"
    HORAS = "HORAS", "Horas"
    MESES = "MESES", "Meses"


class AlcanceDiaNoLaborable(models.TextChoices):
    NACIONAL = "NACIONAL", "Nacional"
    REGIONAL = "REGIONAL", "Regional"
    INSTITUCIONAL = "INSTITUCIONAL", "Institucional"


class Facultad(models.Model):
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=200)
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = "catalogos_facultad"
        ordering = ["nombre"]
        verbose_name_plural = "facultades"

    def __str__(self) -> str:
        return self.nombre


class EscuelaProfesional(models.Model):
    facultad = models.ForeignKey(Facultad, on_delete=models.PROTECT, related_name="escuelas")
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=200)
    # "Determinación de cada facultad" del Art. 14 (spec, aspecto 12).
    permite_tesis_grupal = models.BooleanField(default=False)
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = "catalogos_escuela_profesional"
        ordering = ["nombre"]
        verbose_name_plural = "escuelas profesionales"

    def __str__(self) -> str:
        return self.nombre


class TipoRequisito(models.Model):
    procedimiento = models.CharField(max_length=30, choices=Procedimiento.choices)
    subproceso = models.CharField(
        max_length=30, choices=SubprocesoTitulacion.choices, blank=True, default=""
    )
    codigo = models.CharField(max_length=60)
    descripcion = models.TextField()
    articulo = models.CharField(max_length=60)
    tipo_dato = models.CharField(max_length=30, choices=TipoDato.choices)
    obligatorio = models.BooleanField(default=True)
    # Vacío: aplica a todas las escuelas; con valor: ajuste por escuela (Art. 1).
    escuela = models.ForeignKey(
        EscuelaProfesional, on_delete=models.PROTECT, null=True, blank=True
    )
    vigente = models.BooleanField(default=True)

    class Meta:
        db_table = "catalogos_tipo_requisito"
        constraints = [
            models.UniqueConstraint(
                fields=["codigo"],
                condition=Q(escuela__isnull=True),
                name="tipo_requisito_codigo_general_unico",
            ),
            models.UniqueConstraint(
                fields=["codigo", "escuela"],
                condition=Q(escuela__isnull=False),
                name="tipo_requisito_codigo_por_escuela_unico",
            ),
            # El subproceso solo se usa en TITULACION_TESIS.
            models.CheckConstraint(
                condition=Q(subproceso="") | Q(procedimiento=Procedimiento.TITULACION_TESIS),
                name="tipo_requisito_subproceso_solo_titulacion",
            ),
        ]

    def __str__(self) -> str:
        return self.codigo


class ParametroPlazo(models.Model):
    codigo = models.CharField(max_length=60)
    descripcion = models.TextField()
    articulo = models.CharField(max_length=60)
    cantidad = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unidad = models.CharField(max_length=20, choices=UnidadPlazo.choices)
    escuela = models.ForeignKey(
        EscuelaProfesional, on_delete=models.PROTECT, null=True, blank=True
    )

    class Meta:
        db_table = "catalogos_parametro_plazo"
        constraints = [
            models.UniqueConstraint(
                fields=["codigo"],
                condition=Q(escuela__isnull=True),
                name="parametro_plazo_codigo_general_unico",
            ),
            models.UniqueConstraint(
                fields=["codigo", "escuela"],
                condition=Q(escuela__isnull=False),
                name="parametro_plazo_codigo_por_escuela_unico",
            ),
            models.CheckConstraint(
                condition=Q(cantidad__gte=1), name="parametro_plazo_cantidad_positiva"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.codigo}={self.cantidad} {self.unidad}"


class DiaNoLaborable(models.Model):
    fecha = models.DateField(unique=True)
    descripcion = models.CharField(max_length=200)
    alcance = models.CharField(max_length=20, choices=AlcanceDiaNoLaborable.choices)

    class Meta:
        db_table = "catalogos_dia_no_laborable"
        ordering = ["fecha"]

    def __str__(self) -> str:
        return f"{self.fecha} {self.descripcion}"
