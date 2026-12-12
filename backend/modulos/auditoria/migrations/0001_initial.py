"""RegistroAuditoria de solo inserción (T037; research R10).

El estado de Django es el del modelo: clave primaria compuesta `(id, fecha_hora)` y
`managed = False`. En la base, la tabla se crea particionada por rango de `fecha_hora` con la
misma clave primaria (PostgreSQL exige que incluya la columna de partición) y una partición por
defecto, y un trigger impide UPDATE y DELETE en todas las particiones. TRUNCATE y las
particiones anuales: migración 0002.
"""

import uuid

import django.utils.timezone
from django.db import migrations, models

CREAR = """
CREATE TABLE auditoria_registro (
    id uuid NOT NULL,
    fecha_hora timestamp with time zone NOT NULL,
    usuario_id uuid NULL,
    rol_activo varchar(30) NOT NULL,
    accion varchar(60) NOT NULL,
    entidad varchar(60) NOT NULL,
    entidad_id varchar(64) NOT NULL,
    expediente_id uuid NULL,
    resumen jsonb NOT NULL,
    PRIMARY KEY (id, fecha_hora)
) PARTITION BY RANGE (fecha_hora);

CREATE TABLE auditoria_registro_resto PARTITION OF auditoria_registro DEFAULT;

CREATE INDEX auditoria_registro_fecha_hora_idx ON auditoria_registro (fecha_hora);
CREATE INDEX auditoria_registro_usuario_id_idx ON auditoria_registro (usuario_id);
CREATE INDEX auditoria_registro_expediente_id_idx ON auditoria_registro (expediente_id);

CREATE FUNCTION auditoria_registro_solo_insercion() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'RegistroAuditoria es de solo insercion: % no permitido', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$;

CREATE TRIGGER auditoria_registro_sin_modificar
    BEFORE UPDATE OR DELETE ON auditoria_registro
    FOR EACH ROW EXECUTE FUNCTION auditoria_registro_solo_insercion();
"""

ELIMINAR = """
DROP TABLE IF EXISTS auditoria_registro CASCADE;
DROP FUNCTION IF EXISTS auditoria_registro_solo_insercion();
"""


class Migration(migrations.Migration):
    initial = True

    dependencies: list = []

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="RegistroAuditoria",
                    fields=[
                        # Igual que la clave real de la tabla particionada (abajo).
                        ("pk", models.CompositePrimaryKey(
                            "id", "fecha_hora", blank=True, editable=False, primary_key=True,
                            serialize=False)),
                        ("id", models.UUIDField(default=uuid.uuid4, editable=False)),
                        ("fecha_hora", models.DateTimeField(
                            db_index=True, default=django.utils.timezone.now)),
                        ("usuario_id", models.UUIDField(blank=True, db_index=True, null=True)),
                        ("rol_activo", models.CharField(blank=True, default="", max_length=30)),
                        ("accion", models.CharField(max_length=60)),
                        ("entidad", models.CharField(max_length=60)),
                        ("entidad_id", models.CharField(blank=True, default="", max_length=64)),
                        ("expediente_id", models.UUIDField(blank=True, db_index=True, null=True)),
                        ("resumen", models.JSONField(blank=True, default=dict)),
                    ],
                    options={
                        "db_table": "auditoria_registro",
                        "ordering": ["-fecha_hora"],
                        "managed": False,
                    },
                ),
            ],
            database_operations=[migrations.RunSQL(CREAR, reverse_sql=ELIMINAR)],
        ),
    ]
