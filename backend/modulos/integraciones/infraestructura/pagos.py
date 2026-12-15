"""Adaptador HTTP del servicio de pagos simulado (T066)."""

from datetime import date
from typing import Any

from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.integraciones.aplicacion.puertos import VerificacionRecibo

from .cliente_http import MENSAJE, ClienteHttp, cliente_servicios_simulados


class PagosHttp:
    def __init__(self, cliente: ClienteHttp | None = None) -> None:
        self._cliente = cliente or cliente_servicios_simulados()

    def verificar_recibo(self, numero: str, concepto: str, dni: str) -> VerificacionRecibo:
        datos: Any = self._cliente.obtener_json(
            f"/pagos/recibos/{numero}", {"concepto": concepto, "dni": dni}
        )
        if datos is None:
            raise ServicioExternoNoDisponible(MENSAJE)
        try:
            fecha = datos.get("fecha_pago")
            return VerificacionRecibo(
                numero=str(datos["numero"]),
                valido=bool(datos["valido"]),
                concepto=str(datos["concepto"]),
                monto=float(datos["monto"]),
                fecha_pago=date.fromisoformat(fecha) if fecha else None,
                motivo_rechazo=datos.get("motivo_rechazo"),
            )
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            raise ServicioExternoNoDisponible(MENSAJE) from error
