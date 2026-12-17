"""Ajustes de despliegue de la demostración temporal (pooler, SSL, S3 y protección de produccion).

Cada caso importa la configuración en un proceso aparte, con un entorno controlado, para no
alterar la configuración de las demás pruebas.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
BASE = {
    "SECRET_KEY": "clave-solo-para-esta-prueba-de-configuracion-0123456789",
    "POSTGRES_APP_USER": "app_rol",
    "POSTGRES_APP_PASSWORD": "clave-app-de-prueba",
    "DB_CONEXION": "aplicacion",
    "DOCUMENTOS_DIR": "/datos/documentos",
}
LEER = (
    "import json, importlib, sys; m = importlib.import_module(sys.argv[1]); "
    "d = m.DATABASES['default']; "
    "print(json.dumps({'usuario': d['USER'], 'opciones': d.get('OPTIONS', {}), "
    "'s3': m.S3_ESTILO_DIRECCION, 'hsts': getattr(m, 'SECURE_HSTS_SECONDS', 0)}))"
)


def importar(modulo: str, **variables: str) -> subprocess.CompletedProcess[str]:
    entorno = {k: v for k, v in os.environ.items()
               if not k.startswith(("POSTGRES_", "DB_", "S3_", "DEMO_", "SECURE_"))}
    entorno.update(BASE)
    entorno.update(variables)
    return subprocess.run(
        [sys.executable, "-c", LEER, modulo], cwd=RAIZ, env=entorno,
        capture_output=True, text=True, timeout=60,
    )


def leer(modulo: str, **variables: str) -> dict[str, object]:
    resultado = importar(modulo, **variables)
    assert resultado.returncode == 0, resultado.stderr
    datos: dict[str, object] = json.loads(resultado.stdout)
    return datos


def test_sin_pooler_ni_ssl_conserva_la_conexion_local() -> None:
    datos = leer("config.settings.produccion")
    # connect_timeout acota la espera si PostgreSQL no responde (T173; 3 s por defecto).
    assert datos == {"usuario": "app_rol", "opciones": {"connect_timeout": 3}, "s3": "",
                     "hsts": 0}


def test_pooler_agrega_el_proyecto_al_usuario_de_ambos_roles() -> None:
    assert leer("config.settings.produccion", POSTGRES_POOLER_PROYECTO="abc123",
                POSTGRES_SSLMODE="require")["usuario"] == "app_rol.abc123"
    propietario = leer("config.settings.produccion", POSTGRES_POOLER_PROYECTO="abc123",
                       DB_CONEXION="propietario", POSTGRES_USER="duenio",
                       POSTGRES_PASSWORD="clave-duenio")
    assert propietario["usuario"] == "duenio.abc123"


def test_ssl_estilo_s3_y_hsts_se_leen_del_entorno() -> None:
    datos = leer("config.settings.produccion", POSTGRES_SSLMODE="require",
                 S3_ESTILO_DIRECCION="path", SECURE_HSTS_SECONDS="3600")
    assert datos["opciones"] == {"connect_timeout": 3, "sslmode": "require"}
    assert datos["s3"] == "path"
    assert datos["hsts"] == 3600


def test_tiempo_maximo_de_conexion_se_lee_del_entorno() -> None:
    datos = leer("config.settings.produccion", DB_CONNECT_TIMEOUT="5")
    assert datos["opciones"] == {"connect_timeout": 5}


def test_estilo_s3_invalido_impide_arrancar() -> None:
    resultado = importar("config.settings.produccion", S3_ESTILO_DIRECCION="otro")
    assert resultado.returncode != 0
    assert "S3_ESTILO_DIRECCION" in resultado.stderr


def test_produccion_se_niega_con_la_clave_de_las_cuentas_de_demostracion() -> None:
    resultado = importar("config.settings.produccion", DEMO_CLAVE_USUARIOS="cualquier-valor")
    assert resultado.returncode != 0
    assert "DEMO_CLAVE_USUARIOS" in resultado.stderr
