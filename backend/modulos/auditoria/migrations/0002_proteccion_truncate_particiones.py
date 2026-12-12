"""Protección contra TRUNCATE y particiones anuales de RegistroAuditoria (research R10).

- TRUNCATE: un trigger por sentencia en la tabla particionada no se dispara al vaciar una
  partición directamente (comprobado en PostgreSQL 17), por eso cada partición tiene el suyo.
  Los triggers de fila de UPDATE y DELETE sí se clonan solos en cada partición nueva.
- `auditoria_crear_particion_anual(anio)` crea la partición de un año (1 de enero a 1 de enero,
  hora de Lima) con su trigger de TRUNCATE y sin privilegios para PUBLIC. Debe crearse antes de
  que llegue el primer registro de ese año: si la partición por defecto ya tiene filas de ese
  rango, PostgreSQL rechaza crearla (y nunca se mueven ni borran registros para lograrlo). La
  creación periódica la hará una tarea de mantenimiento (pendiente con la retención, R10).
- Solo el propietario de la tabla puede crear particiones: la función no concede nada al rol de
  la aplicación (`preparar_rol_aplicacion`) y se retira el permiso de ejecución a PUBLIC.
"""

from django.db import migrations

CREAR = """
CREATE TRIGGER auditoria_registro_sin_vaciar
    BEFORE TRUNCATE ON auditoria_registro
    FOR EACH STATEMENT EXECUTE FUNCTION auditoria_registro_solo_insercion();
CREATE TRIGGER auditoria_registro_sin_vaciar
    BEFORE TRUNCATE ON auditoria_registro_resto
    FOR EACH STATEMENT EXECUTE FUNCTION auditoria_registro_solo_insercion();

REVOKE ALL ON auditoria_registro, auditoria_registro_resto FROM PUBLIC;

CREATE FUNCTION auditoria_crear_particion_anual(anio integer) RETURNS text
LANGUAGE plpgsql AS $$
DECLARE
    nombre text := format('auditoria_registro_%s', anio);
BEGIN
    IF anio < 2000 OR anio > 2999 THEN
        RAISE EXCEPTION 'Año fuera de rango: %', anio;
    END IF;
    IF to_regclass(nombre) IS NOT NULL THEN
        RETURN nombre;
    END IF;
    EXECUTE format(
        'CREATE TABLE %I PARTITION OF auditoria_registro FOR VALUES FROM (%L) TO (%L)',
        nombre,
        make_timestamptz(anio, 1, 1, 0, 0, 0, 'America/Lima'),
        make_timestamptz(anio + 1, 1, 1, 0, 0, 0, 'America/Lima')
    );
    EXECUTE format(
        'CREATE TRIGGER auditoria_registro_sin_vaciar BEFORE TRUNCATE ON %I '
        'FOR EACH STATEMENT EXECUTE FUNCTION auditoria_registro_solo_insercion()',
        nombre
    );
    EXECUTE format('REVOKE ALL ON %I FROM PUBLIC', nombre);
    RETURN nombre;
END;
$$;
REVOKE EXECUTE ON FUNCTION auditoria_crear_particion_anual(integer) FROM PUBLIC;
REVOKE EXECUTE ON FUNCTION auditoria_registro_solo_insercion() FROM PUBLIC;
"""

ELIMINAR = """
DROP FUNCTION IF EXISTS auditoria_crear_particion_anual(integer);
DROP TRIGGER IF EXISTS auditoria_registro_sin_vaciar ON auditoria_registro_resto;
DROP TRIGGER IF EXISTS auditoria_registro_sin_vaciar ON auditoria_registro;
"""


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0001_initial")]

    operations = [migrations.RunSQL(CREAR, reverse_sql=ELIMINAR)]
