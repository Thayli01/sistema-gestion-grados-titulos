"""Comprobación previa al arranque de una réplica (research R10, R19).

La ejecuta Gunicorn una vez, antes de crear sus procesos (`on_starting` en
config/gunicorn.conf.py). No migra ni crea nada: solo se niega a servir si
- no puede conectarse (p. ej. el rol de la aplicación aún no existe: falta
  `docker compose run --rm migrador`);
- está conectada con un superusuario o con el propietario de la auditoría (podría alterarla);
- hay migraciones sin aplicar.
Si falla, Gunicorn termina, el puerto no se abre y el `healthcheck` de la réplica no pasa.
"""

from django.db import DatabaseError, connections
from django.db.migrations.executor import MigrationExecutor

TABLA_PROTEGIDA = "auditoria_registro"
INSTRUCCION = "Ejecute primero: docker compose run --rm migrador"


def problemas_de_arranque(alias: str = "default") -> list[str]:
    conexion = connections[alias]
    try:
        with conexion.cursor() as cursor:
            cursor.execute(
                "SELECT current_user, r.rolsuper, "
                "  (SELECT pg_get_userbyid(c.relowner) FROM pg_class c "
                "   WHERE c.oid = to_regclass(%s)) "
                "FROM pg_roles r WHERE r.rolname = current_user",
                [TABLA_PROTEGIDA],
            )
            usuario, superusuario, propietario = cursor.fetchone()
        plan = MigrationExecutor(conexion).migration_plan(
            MigrationExecutor(conexion).loader.graph.leaf_nodes()
        )
    except DatabaseError as error:
        primera = str(error).strip().splitlines()[0] if str(error).strip() else type(error)
        return [f"No se pudo usar la base de datos ({primera}). {INSTRUCCION}"]

    problemas = []
    if superusuario:
        problemas.append(f"El rol {usuario} es superusuario: use el rol de la aplicación.")
    if propietario is not None and propietario == usuario:
        problemas.append(
            f"El rol {usuario} es propietario de {TABLA_PROTEGIDA}: use el rol de la aplicación."
        )
    if plan:
        problemas.append(f"Hay {len(plan)} migraciones sin aplicar. {INSTRUCCION}")
    if propietario is None and not plan:
        problemas.append(f"No existe {TABLA_PROTEGIDA}. {INSTRUCCION}")
    return problemas


def main() -> int:
    """`python -m modulos.compartido.infraestructura.arranque`: la misma comprobación fuera de
    Gunicorn (la usa la integración continua). Devuelve 0 si la réplica puede arrancar."""
    import os
    import sys

    import django

    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE", f"config.settings.{os.environ.get('ENTORNO', 'produccion')}"
    )
    django.setup()
    problemas = problemas_de_arranque()
    connections.close_all()
    if problemas:
        print("La réplica no arranca: " + " ".join(problemas), file=sys.stderr)
        return 1
    print("La réplica puede arrancar.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
