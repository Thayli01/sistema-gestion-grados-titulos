"""Registro de auditoría de solo inserción (T037; research R10; Constitución, Principio III).

- Sin campo de dirección IP (decisión del 2026-12-11).
- `usuario_id` y `expediente_id` son identificadores sin restricción de integridad referencial,
  para conservar los registros al restaurar una base (research R16).
- La tabla está particionada por rango de `fecha_hora`: una partición por año
  (`auditoria_crear_particion_anual`) y una partición por defecto. PostgreSQL exige que la clave
  primaria de una tabla particionada incluya la columna de partición, por eso la clave es
  `(id, fecha_hora)`, y el modelo la declara igual (`CompositePrimaryKey`): el estado del ORM y
  el de la base coinciden. `id` (UUID aleatorio) sigue identificando un registro por sí solo.
- `managed = False`: Django no crea ni modifica esta tabla; su esquema (particiones, triggers y
  privilegios) lo definen las migraciones 0001 y 0002 con SQL propio. Por eso tampoco la vacía
  `flush` (lo usan las pruebas transaccionales), que chocaría con la protección contra TRUNCATE.
- Protección en dos capas:
  1. privilegios: el rol de la aplicación solo tiene SELECT e INSERT
     (`manage.py preparar_rol_aplicacion`);
  2. triggers: UPDATE, DELETE y TRUNCATE fallan en la tabla y en cada partición, también para
     el propietario.
- La retención sigue pendiente de validación institucional: el sistema no elimina registros.
"""

import uuid

from django.db import models
from django.utils import timezone


class RegistroAuditoria(models.Model):
    pk = models.CompositePrimaryKey("id", "fecha_hora")
    id = models.UUIDField(default=uuid.uuid4, editable=False)
    fecha_hora = models.DateTimeField(default=timezone.now, db_index=True)
    usuario_id = models.UUIDField(null=True, blank=True, db_index=True)
    rol_activo = models.CharField(max_length=30, blank=True, default="")
    accion = models.CharField(max_length=60)
    entidad = models.CharField(max_length=60)
    entidad_id = models.CharField(max_length=64, blank=True, default="")
    expediente_id = models.UUIDField(null=True, blank=True, db_index=True)
    resumen = models.JSONField(default=dict, blank=True)

    class Meta:
        managed = False
        db_table = "auditoria_registro"
        ordering = ["-fecha_hora"]

    def __str__(self) -> str:
        return f"{self.fecha_hora:%Y-%m-%d %H:%M} {self.accion} {self.entidad}"
