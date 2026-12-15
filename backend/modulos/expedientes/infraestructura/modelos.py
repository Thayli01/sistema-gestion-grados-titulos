"""Modelos del ORM del núcleo de expedientes (T040; data-model §3; research R2, R18, R19).

- Los campos de tipo y de estado (`Expediente.estado`, `Subproceso.tipo` y `estado`,
  `Decision.tipo`, `RecepcionFisica.tramite`) son **texto** validado por la aplicación contra lo
  que inscribe cada procedimiento. Ninguno lleva en la base una enumeración ni una restricción
  con valores de bachiller o titulación ("Vocabulario extensible").
- Restricciones en la base, última barrera aunque falle el bloqueo ("Concurrencia e
  integridad"): `Expediente.codigo` único; `ContadorExpediente (procedimiento, anio)` único;
  `RecepcionFisica (numero_expediente_oficial, anio)` único; `Decision (etapa, tipo, documento)`
  único; unicidades parciales de `Subproceso`; una sola versión vigente de cada requisito.
- Nada se borra: las FK usan PROTECT y los documentos se reemplazan con `reemplazado_por`.
- "Vencida" no es un campo de `Etapa`: es una condición calculada (dominio/etapa.py).
"""

import uuid
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from modulos.catalogos.infraestructura.modelos import (
    EscuelaProfesional,
    Procedimiento,
    TipoRequisito,
)
from modulos.expedientes.dominio.etapa import EstadoEtapa as EstadoEtapaDominio
from modulos.identidad.infraestructura.modelos import Estudiante, Rol

ZONA_LIMA = ZoneInfo("America/Lima")
TEXTO_TIPO = 60  # longitud de los textos de tipo y estado


class EstadoEtapa(models.TextChoices):
    PENDIENTE = EstadoEtapaDominio.PENDIENTE.value, "Pendiente"
    EN_CURSO = EstadoEtapaDominio.EN_CURSO.value, "En curso"
    OBSERVADA = EstadoEtapaDominio.OBSERVADA.value, "Observada"
    COMPLETADA = EstadoEtapaDominio.COMPLETADA.value, "Completada"
    ANULADA = EstadoEtapaDominio.ANULADA.value, "Anulada"


class ClaseDocumento(models.TextChoices):
    REQUISITO = "REQUISITO", "Requisito"
    CONSTANCIA_RECEPCION = "CONSTANCIA_RECEPCION", "Constancia de recepción"
    DICTAMEN = "DICTAMEN", "Dictamen"
    ACTO_ADMINISTRATIVO = "ACTO_ADMINISTRATIVO", "Acto administrativo"
    RESOLUCION = "RESOLUCION", "Resolución"
    ACTA = "ACTA", "Acta"
    # Sustento que adjunta quien registra el retiro de un integrante (Art. 23); solo lo crea ese
    # registro, no la carga genérica de documentos.
    SUSTENTO = "SUSTENTO", "Sustento"


class VerificacionExterna(models.TextChoices):
    PENDIENTE = "PENDIENTE", "Pendiente"
    VERIFICADO = "VERIFICADO", "Verificado"
    RECHAZADO = "RECHAZADO", "Rechazado"
    NO_DISPONIBLE = "NO_DISPONIBLE", "No disponible"


class EstadoObservacion(models.TextChoices):
    PENDIENTE = "PENDIENTE", "Pendiente"
    LEVANTADA = "LEVANTADA", "Levantada"


class ResultadoDecision(models.TextChoices):
    FAVORABLE = "FAVORABLE", "Favorable"
    DESFAVORABLE = "DESFAVORABLE", "Desfavorable"


class Expediente(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    codigo = models.CharField(max_length=20, unique=True)
    procedimiento = models.CharField(max_length=30, choices=Procedimiento.choices)
    escuela = models.ForeignKey(EscuelaProfesional, on_delete=models.PROTECT)
    estado = models.CharField(max_length=TEXTO_TIPO)
    subproceso_actual = models.CharField(max_length=TEXTO_TIPO, blank=True, default="")
    etapa_actual = models.ForeignKey(
        "Etapa", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    parametros_congelados = models.JSONField(default=dict, blank=True)
    creado_en = models.DateTimeField(default=timezone.now)
    cerrado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "expedientes_expediente"
        ordering = ["-creado_en"]

    def __str__(self) -> str:
        return self.codigo


class ContadorExpediente(models.Model):
    """Correlativo de `Expediente.codigo` por procedimiento y año (research R19)."""

    procedimiento = models.CharField(max_length=30, choices=Procedimiento.choices)
    anio = models.PositiveIntegerField()
    ultimo = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "expedientes_contador"
        constraints = [
            models.UniqueConstraint(
                fields=["procedimiento", "anio"], name="contador_expediente_unico"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.procedimiento}-{self.anio}: {self.ultimo}"


class IntegranteExpediente(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(
        Expediente, on_delete=models.PROTECT, related_name="integrantes"
    )
    estudiante = models.ForeignKey(Estudiante, on_delete=models.PROTECT)
    orden = models.PositiveSmallIntegerField()

    class Meta:
        db_table = "expedientes_integrante"
        ordering = ["orden"]
        constraints = [
            models.UniqueConstraint(fields=["expediente", "orden"], name="integrante_orden_unico"),
            models.UniqueConstraint(
                fields=["expediente", "estudiante"], name="integrante_estudiante_unico"
            ),
            models.CheckConstraint(condition=Q(orden__in=[1, 2]), name="integrante_orden_1_o_2"),
        ]

    def __str__(self) -> str:
        return f"{self.expediente_id} #{self.orden}"


class Subproceso(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(
        Expediente, on_delete=models.PROTECT, related_name="subprocesos"
    )
    tipo = models.CharField(max_length=TEXTO_TIPO)
    integrante = models.ForeignKey(
        IntegranteExpediente, on_delete=models.PROTECT, null=True, blank=True
    )
    estado = models.CharField(max_length=TEXTO_TIPO)
    etapa_actual = models.ForeignKey(
        "Etapa", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    iniciado_en = models.DateTimeField(null=True, blank=True)
    concluido_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "expedientes_subproceso"
        ordering = ["iniciado_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["expediente", "tipo"],
                condition=Q(integrante__isnull=True),
                name="subproceso_tipo_comun_unico",
            ),
            models.UniqueConstraint(
                fields=["expediente", "tipo", "integrante"],
                condition=Q(integrante__isnull=False),
                name="subproceso_tipo_integrante_unico",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tipo} ({self.estado})"


class Etapa(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(Expediente, on_delete=models.PROTECT, related_name="etapas")
    subproceso = models.ForeignKey(
        Subproceso, on_delete=models.PROTECT, null=True, blank=True, related_name="etapas"
    )
    codigo = models.CharField(max_length=TEXTO_TIPO)
    nombre = models.CharField(max_length=200)
    rol_responsable = models.CharField(max_length=30, choices=Rol.choices)
    responsable = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="+",
    )
    estado = models.CharField(max_length=20, choices=EstadoEtapa.choices)
    inicio = models.DateTimeField(null=True, blank=True)
    vence = models.DateTimeField(null=True, blank=True)
    completada_en = models.DateTimeField(null=True, blank=True)
    creada_en = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "expedientes_etapa"
        ordering = ["creada_en"]

    def __str__(self) -> str:
        return f"{self.codigo} ({self.estado})"


class Documento(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(
        Expediente, on_delete=models.PROTECT, related_name="documentos"
    )
    subproceso = models.ForeignKey(
        Subproceso, on_delete=models.PROTECT, null=True, blank=True, related_name="documentos"
    )
    tipo_requisito = models.ForeignKey(
        TipoRequisito, on_delete=models.PROTECT, null=True, blank=True
    )
    clase = models.CharField(max_length=30, choices=ClaseDocumento.choices)
    archivo = models.CharField(max_length=255, blank=True, default="")
    nombre_archivo = models.CharField(max_length=255, blank=True, default="")
    tipo_contenido = models.CharField(max_length=60, blank=True, default="")
    sha256 = models.CharField(max_length=64, blank=True, default="")
    numero = models.CharField(max_length=60, blank=True, default="")
    fecha_emision = models.DateField(null=True, blank=True)
    datos = models.JSONField(null=True, blank=True)
    verificacion_externa = models.CharField(
        max_length=20, choices=VerificacionExterna.choices, blank=True, default=""
    )
    subido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    subido_en = models.DateTimeField(default=timezone.now)
    reemplazado_por = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="reemplaza_a"
    )

    class Meta:
        db_table = "expedientes_documento"
        ordering = ["subido_en"]
        constraints = [
            # Versiones (decisión del 2026-12-12): una sola versión vigente por requisito y
            # subproceso; los nulos de `subproceso` cuentan como iguales.
            models.UniqueConstraint(
                fields=["expediente", "subproceso", "tipo_requisito"],
                condition=Q(clase="REQUISITO", reemplazado_por__isnull=True),
                nulls_distinct=False,
                name="documento_requisito_vigente_unico",
            ),
            models.CheckConstraint(
                condition=~Q(clase="REQUISITO") | Q(tipo_requisito__isnull=False),
                name="documento_requisito_con_tipo",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.clase} {self.id}"


class Observacion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    etapa = models.ForeignKey(Etapa, on_delete=models.PROTECT, related_name="observaciones")
    ronda = models.PositiveSmallIntegerField()
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    texto = models.TextField()
    estado = models.CharField(
        max_length=20, choices=EstadoObservacion.choices, default=EstadoObservacion.PENDIENTE
    )
    plazo_levantamiento = models.DateTimeField(null=True, blank=True)
    creada_en = models.DateTimeField(default=timezone.now)
    levantada_en = models.DateTimeField(null=True, blank=True)
    comentario_levantamiento = models.TextField(blank=True, default="")
    documento_levantamiento = models.ForeignKey(
        Documento, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "expedientes_observacion"
        ordering = ["creada_en"]
        constraints = [
            models.CheckConstraint(condition=~Q(texto=""), name="observacion_texto_obligatorio"),
            models.CheckConstraint(condition=Q(ronda__gte=1), name="observacion_ronda_positiva"),
        ]

    def __str__(self) -> str:
        return f"Ronda {self.ronda} ({self.estado})"


class Decision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(
        Expediente, on_delete=models.PROTECT, related_name="decisiones"
    )
    etapa = models.ForeignKey(Etapa, on_delete=models.PROTECT, related_name="decisiones")
    tipo = models.CharField(max_length=TEXTO_TIPO)
    resultado = models.CharField(max_length=20, choices=ResultadoDecision.choices)
    documento = models.ForeignKey(Documento, on_delete=models.PROTECT, related_name="+")
    registrada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    rol_activo = models.CharField(max_length=30, choices=Rol.choices)
    registrada_en = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "expedientes_decision"
        ordering = ["registrada_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["etapa", "tipo", "documento"], name="decision_etapa_tipo_documento_unica"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.tipo} {self.resultado}"


class RecepcionFisica(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expediente = models.ForeignKey(
        Expediente, on_delete=models.PROTECT, related_name="recepciones"
    )
    subproceso = models.ForeignKey(
        Subproceso, on_delete=models.PROTECT, null=True, blank=True, related_name="recepciones"
    )
    tramite = models.CharField(max_length=TEXTO_TIPO)
    numero_expediente_oficial = models.CharField(max_length=40)
    anio = models.PositiveIntegerField(editable=False)
    fecha_oficial = models.DateTimeField()
    constancia = models.ForeignKey(Documento, on_delete=models.PROTECT, related_name="+")
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    registrada_en = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "expedientes_recepcion_fisica"
        ordering = ["fecha_oficial"]
        constraints = [
            models.UniqueConstraint(
                fields=["numero_expediente_oficial", "anio"], name="recepcion_numero_anio_unico"
            ),
            models.CheckConstraint(
                condition=~Q(numero_expediente_oficial=""), name="recepcion_numero_obligatorio"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.numero_expediente_oficial}/{self.anio}"

    def save(self, *args: object, **kwargs: object) -> None:
        # El año se calcula en la hora de Lima a partir de la fecha oficial y no se edita.
        self.anio = self.fecha_oficial.astimezone(ZONA_LIMA).year
        super().save(*args, **kwargs)  # type: ignore[arg-type]
