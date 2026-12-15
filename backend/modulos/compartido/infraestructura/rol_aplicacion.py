"""Rol de PostgreSQL con privilegios mínimos para la aplicación (research R10, R19).

Las réplicas del backend se conectan con este rol, que no es superusuario ni propietario de
ninguna tabla. Por eso no puede desactivar triggers, cambiar `session_replication_role`, borrar
tablas ni crear objetos. Las migraciones y el mantenimiento usan el rol propietario, que solo
recibe el servicio `migrador` (docker-compose.yml).

Privilegios del rol:
- SELECT, INSERT, UPDATE y DELETE en las tablas del esquema `public`; nunca TRUNCATE.
- Sin DELETE en las tablas con `PRIVILEGIOS_RESTRINGIDOS` (versión de la caché de catálogos y
  núcleo de expedientes).
- Solo SELECT en `django_migrations`.
- En las tablas de solo inserción (la auditoría) y en todas sus particiones: solo SELECT e
  INSERT en la tabla particionada y ningún privilegio en las particiones.

Se aplica después de cada `migrate` (las tablas nuevas reciben sus privilegios explícitamente),
y es idempotente. Además comprueba que cada partición de la auditoría tenga su trigger contra
TRUNCATE y lo agrega si falta (p. ej. a una partición creada a mano).
"""

import re
from typing import Any

TABLAS_SOLO_INSERCION = ("auditoria_registro",)
# Objetos con privilegios menores que los generales (research R11, T030). La versión de la caché
# de catálogos solo se consulta e incrementa: sin DELETE, la versión no vuelve a 0; sin UPDATE
# sobre la secuencia (setval), sus valores no se repiten. USAGE basta para nextval.
# Las tablas del núcleo de expedientes no se borran (data-model §3: los documentos se reemplazan
# y las demás entidades se conservan): el rol de la aplicación no tiene DELETE sobre ellas (F4).
TABLAS_EXPEDIENTES_SIN_BORRADO = (
    "expedientes_expediente", "expedientes_contador", "expedientes_integrante",
    "expedientes_subproceso", "expedientes_etapa", "expedientes_documento",
    "expedientes_observacion", "expedientes_decision", "expedientes_recepcion_fisica",
)
PRIVILEGIOS_RESTRINGIDOS = {
    "catalogos_version_cache": ("TABLE", "SELECT, INSERT, UPDATE"),
    "catalogos_version_cache_seq": ("SEQUENCE", "USAGE"),
    **{tabla: ("TABLE", "SELECT, INSERT, UPDATE") for tabla in TABLAS_EXPEDIENTES_SIN_BORRADO},
}
TRIGGER_SIN_VACIAR = "auditoria_registro_sin_vaciar"
FUNCION_SOLO_INSERCION = "auditoria_registro_solo_insercion"
NOMBRE_VALIDO = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def _q(nombre: str) -> str:
    """Identificador entre comillas dobles (los nombres ya están validados o vienen del
    catálogo de PostgreSQL)."""
    return '"' + nombre.replace('"', '""') + '"'


def validar_nombre_rol(rol: str) -> None:
    if not NOMBRE_VALIDO.fullmatch(rol):
        raise ValueError("POSTGRES_APP_USER debe tener solo minúsculas, dígitos y '_'.")


# Columna de pg_roles y atributo de ALTER ROLE que el rol de la aplicación nunca debe tener.
ATRIBUTOS = (
    ("rolsuper", "SUPERUSER"), ("rolcreatedb", "CREATEDB"), ("rolcreaterole", "CREATEROLE"),
    ("rolreplication", "REPLICATION"), ("rolbypassrls", "BYPASSRLS"),
)


def asegurar_rol(cursor: Any, rol: str, verificador_clave: str | None) -> bool:
    """Crea o actualiza el rol con LOGIN y sin atributos privilegiados. `verificador_clave` es
    el hash SCRAM calculado en el cliente (la clave nunca viaja en texto plano), o None para un
    rol sin inicio de sesión (pruebas). Devuelve True si el rol se creó."""
    validar_nombre_rol(rol)
    cursor.execute(
        f"SELECT current_user, {', '.join(c for c, _ in ATRIBUTOS)} FROM pg_roles "
        "WHERE rolname = current_user"
    )
    actual, *propios = cursor.fetchone()
    if actual == rol:
        raise ValueError("El rol de la aplicación no puede ser el rol propietario.")
    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [rol])
    creado = cursor.fetchone() is None
    if creado:
        cursor.execute(f"CREATE ROLE {_q(rol)}")
    # Un propietario sin SUPERUSER (p. ej. el rol `postgres` de una base gestionada) solo puede
    # escribir los atributos que él mismo tiene; los demás se omiten (un rol así no puede
    # otorgarlos) y el resultado se comprueba abajo.
    superusuario = propios[0]
    atributos = " ".join(
        [f"NO{nombre}" for (_, nombre), tiene in zip(ATRIBUTOS, propios, strict=True)
         if superusuario or tiene] + ["INHERIT"]
    )
    if verificador_clave is None:
        cursor.execute(f"ALTER ROLE {_q(rol)} WITH NOLOGIN {atributos}")
    else:
        cursor.execute(
            f"ALTER ROLE {_q(rol)} WITH LOGIN {atributos} PASSWORD %s", [verificador_clave]
        )
    cursor.execute(
        f"SELECT {' OR '.join(c for c, _ in ATRIBUTOS)} FROM pg_roles WHERE rolname = %s",
        [rol],
    )
    if cursor.fetchone()[0]:
        raise ValueError(f"El rol {rol} conserva atributos privilegiados.")
    return creado


def particiones_de(cursor: Any, tabla: str) -> list[str]:
    cursor.execute(
        "SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid "
        "WHERE i.inhparent = %s::regclass ORDER BY c.relname",
        [tabla],
    )
    return [fila[0] for fila in cursor.fetchall()]


def particiones_sin_trigger_truncate(cursor: Any, tabla: str) -> list[str]:
    cursor.execute(
        "SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid "
        "WHERE i.inhparent = %s::regclass AND NOT EXISTS ("
        "  SELECT 1 FROM pg_trigger t WHERE t.tgrelid = c.oid AND t.tgname = %s)",
        [tabla, TRIGGER_SIN_VACIAR],
    )
    return [fila[0] for fila in cursor.fetchall()]


def aplicar_privilegios(cursor: Any, rol: str) -> list[str]:
    """Concede los privilegios del rol y protege las tablas de solo inserción. Devuelve las
    particiones a las que agregó el trigger contra TRUNCATE."""
    validar_nombre_rol(rol)
    r = _q(rol)
    cursor.execute("SELECT current_database()")
    base = cursor.fetchone()[0]
    cursor.execute(f"GRANT CONNECT ON DATABASE {_q(base)} TO {r}")
    cursor.execute(f"GRANT USAGE ON SCHEMA public TO {r}")
    cursor.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {r}")
    cursor.execute(f"GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {r}")
    cursor.execute(f"REVOKE ALL ON django_migrations FROM {r}")
    cursor.execute(f"GRANT SELECT ON django_migrations TO {r}")

    for objeto, (tipo, privilegios) in PRIVILEGIOS_RESTRINGIDOS.items():
        cursor.execute("SELECT to_regclass(%s)", [objeto])
        if cursor.fetchone()[0] is not None:  # existe solo tras la migración que lo crea
            cursor.execute(f"REVOKE ALL ON {tipo} {_q(objeto)} FROM {r}, PUBLIC")
            cursor.execute(f"GRANT {privilegios} ON {tipo} {_q(objeto)} TO {r}")

    reparadas: list[str] = []
    for tabla in TABLAS_SOLO_INSERCION:
        particiones = particiones_de(cursor, tabla)
        for nombre in (tabla, *particiones):
            cursor.execute(f"REVOKE ALL ON {_q(nombre)} FROM {r}, PUBLIC")
        cursor.execute(f"GRANT SELECT, INSERT ON {_q(tabla)} TO {r}")
        for particion in particiones_sin_trigger_truncate(cursor, tabla):
            cursor.execute(
                f"CREATE TRIGGER {TRIGGER_SIN_VACIAR} BEFORE TRUNCATE ON {_q(particion)} "
                f"FOR EACH STATEMENT EXECUTE FUNCTION {FUNCION_SOLO_INSERCION}()"
            )
            reparadas.append(particion)
    return reparadas
