"""Filtro central del resumen de auditoría (T038; research R10).

Todo resumen pasa por aquí antes de guardarse. Quita, a cualquier profundidad:
- claves sensibles: contraseñas, claves, tokens, secretos, sesión, CSRF, cookies, direcciones
  IP, contenido de documentos, texto libre (p. ej. de observaciones) y datos personales
  (DNI, nombres, apellidos, correo, teléfono, dirección, fecha de nacimiento);
- valores que parecen direcciones IP, aunque la clave no lo indique;
- binarios y textos largos (más de 200 caracteres), que serían contenido o texto libre.

El resumen solo conserva nombres de campo, códigos, identificadores internos y valores no
sensibles, por ejemplo `{"estado": {"antes": "EN_ESCUELA", "despues": "EN_COMISION"}}`.
"""

import ipaddress
import re
import unicodedata
from collections.abc import Mapping
from typing import Any

LONGITUD_MAXIMA = 200

PALABRAS_PROHIBIDAS = frozenset({
    "ip", "ips", "clave", "claves", "dni", "nombre", "nombres", "texto", "contenido",
    "direccion", "domicilio", "archivo_contenido", "observacion_texto", "pwd",
})
FRAGMENTOS_PROHIBIDOS = (
    "password", "contrasena", "token", "secret", "secreto", "sesion", "session", "csrf",
    "cookie", "forwarded", "remote_addr", "apellido", "correo", "email", "telefono", "celular",
    "nacimiento", "authorization", "credencial",
)


def _normalizar(clave: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", clave).encode("ascii", "ignore").decode()
    return sin_tildes.lower()


def clave_prohibida(clave: str) -> bool:
    normal = _normalizar(clave)
    palabras = set(re.split(r"[^a-z0-9]+", normal))
    return bool(palabras & PALABRAS_PROHIBIDAS) or any(f in normal for f in FRAGMENTOS_PROHIBIDOS)


def parece_ip(valor: str) -> bool:
    candidato = valor.strip().split("%")[0]
    if ":" in candidato and candidato.count(":") == 1:  # "host:puerto"
        candidato = candidato.split(":")[0]
    try:
        ipaddress.ip_address(candidato)
    except ValueError:
        return False
    return True


def _valor_permitido(valor: Any) -> tuple[bool, Any]:
    if valor is None or isinstance(valor, bool | int | float):
        return True, valor
    if isinstance(valor, str):
        if len(valor) > LONGITUD_MAXIMA or parece_ip(valor):
            return False, None
        return True, valor
    if isinstance(valor, Mapping):
        return True, filtrar_resumen(valor)
    if isinstance(valor, list | tuple):
        elementos = [v for ok, v in map(_valor_permitido, valor) if ok]
        return True, elementos
    return False, None  # bytes, archivos y cualquier otro objeto


def filtrar_resumen(resumen: Mapping[str, Any]) -> dict[str, Any]:
    resultado: dict[str, Any] = {}
    for clave, valor in resumen.items():
        if clave_prohibida(str(clave)):
            continue
        permitido, filtrado = _valor_permitido(valor)
        if permitido:
            resultado[str(clave)] = filtrado
    return resultado
