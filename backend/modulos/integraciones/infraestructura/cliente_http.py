"""Cliente HTTP base de las integraciones (T049; research R12).

- Tiempo de espera fijo por solicitud (INTEGRACIONES_TIMEOUT_S).
- Tiempo agotado, conexión rechazada, respuesta 5xx o JSON inválido → `ServicioExternoNoDisponible`,
  sin detalles de red en el mensaje.
- 404 → `None` (el recurso no existe en el sistema externo).
- La cabecera `X-Api-Key` solo se envía al servicio simulado: es su autenticación, no la de un
  sistema real (cada integración real tendrá su adaptador y su autenticación propios).
- No registra la URL ni el cuerpo: pueden llevar datos personales.
"""

from typing import Any

import httpx
from django.conf import settings

from modulos.compartido.dominio.errores import ServicioExternoNoDisponible

MENSAJE = "El servicio externo no está disponible. Intente de nuevo más tarde."


class ClienteHttp:
    def __init__(
        self,
        url_base: str,
        cabeceras: dict[str, str] | None = None,
        timeout_s: float = 5.0,
        transporte: httpx.BaseTransport | None = None,
    ) -> None:
        self._cliente = httpx.Client(
            base_url=url_base, headers=cabeceras or {}, timeout=timeout_s, transport=transporte
        )

    def obtener_json(self, ruta: str, parametros: dict[str, str] | None = None) -> Any | None:
        try:
            respuesta = self._cliente.get(ruta, params=parametros)
        except httpx.HTTPError as error:
            raise ServicioExternoNoDisponible(MENSAJE) from error
        if respuesta.status_code == 404:
            return None
        if respuesta.status_code != 200:
            raise ServicioExternoNoDisponible(MENSAJE)
        try:
            return respuesta.json()
        except ValueError as error:
            raise ServicioExternoNoDisponible(MENSAJE) from error


    def enviar_archivo(
        self, ruta: str, campos: dict[str, str], nombre: str, contenido: bytes
    ) -> Any:
        """POST multipart con un archivo; mismas reglas de error que `obtener_json`."""
        try:
            respuesta = self._cliente.post(
                ruta, data=campos, files={"archivo": (nombre, contenido)}
            )
        except httpx.HTTPError as error:
            raise ServicioExternoNoDisponible(MENSAJE) from error
        if respuesta.status_code != 200:
            raise ServicioExternoNoDisponible(MENSAJE)
        try:
            return respuesta.json()
        except ValueError as error:
            raise ServicioExternoNoDisponible(MENSAJE) from error


def cliente_servicios_simulados(transporte: httpx.BaseTransport | None = None) -> ClienteHttp:
    return ClienteHttp(
        f"{settings.MOCK_SERVICIOS_URL.rstrip('/')}/mock/v1",
        cabeceras={"X-Api-Key": settings.MOCK_SERVICIOS_API_KEY},
        timeout_s=settings.INTEGRACIONES_TIMEOUT_S,
        transporte=transporte,
    )
