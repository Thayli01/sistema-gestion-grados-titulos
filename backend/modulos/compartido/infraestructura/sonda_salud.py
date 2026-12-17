"""Sonda del healthcheck del servicio `backend` en Docker Compose (T173; research R19).

    python -m modulos.compartido.infraestructura.sonda_salud

Consulta `GET /api/v1/salud` de la propia réplica con `urllib.request`, porque la imagen no
incluye `curl` ni `wget` y no se instala ninguna herramienta. Termina con código 0 solo si la
respuesta es 200 con `{"estado": "LISTO"}`; con 503, sin respuesta o ante cualquier otro error,
termina con 1. No imprime nada: Docker solo usa el código de salida.

La cabecera `Host` es el primer nombre de `ALLOWED_HOSTS` (o `localhost`), para que Django no
rechace la solicitud con 400 en un despliegue que no admite `localhost`. No importa Django.
"""

import json
import os
import sys
import urllib.error
import urllib.request

URL = "http://127.0.0.1:8000/api/v1/salud"
TIEMPO_ESPERA = 2.5


def nombre_host() -> str:
    for nombre in os.environ.get("ALLOWED_HOSTS", "").split(","):
        nombre = nombre.strip().lstrip(".")
        if nombre and nombre != "*":
            return nombre
    return "localhost"


def lista(url: str = URL) -> bool:
    solicitud = urllib.request.Request(url, headers={"Host": nombre_host()})
    try:
        with urllib.request.urlopen(solicitud, timeout=TIEMPO_ESPERA) as respuesta:
            cuerpo = json.loads(respuesta.read(256))
            return respuesta.status == 200 and cuerpo.get("estado") == "LISTO"
    except (urllib.error.URLError, OSError, ValueError):
        return False


if __name__ == "__main__":
    sys.exit(0 if lista() else 1)
