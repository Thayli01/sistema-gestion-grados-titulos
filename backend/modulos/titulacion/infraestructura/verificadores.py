"""Verificación de los recibos de la titulación con el servicio de pagos (Art. 15 c, 24 c, 29 b,
73 b; research R12).

El número de recibo (`datos.numero_recibo`) se verifica para el concepto de cada requisito y el
DNI del estudiante que lo presenta. Si el servicio no responde, el adaptador lanza
`ServicioExternoNoDisponible` y el núcleo deja el documento en NO_DISPONIBLE para reintentarlo.
"""

from modulos.expedientes.aplicacion.puertos import DocumentoDatos
from modulos.identidad.infraestructura.modelos import Usuario
from modulos.integraciones.aplicacion.puertos import Pagos
from modulos.integraciones.infraestructura.pagos import PagosHttp


class VerificadorReciboTitulacion:
    def __init__(self, concepto: str, pagos: Pagos | None = None) -> None:
        self._concepto = concepto
        self._pagos = pagos

    def verificar(self, documento: DocumentoDatos) -> str:
        numero = str((documento.datos or {}).get("numero_recibo", "")).strip()
        dni = Usuario.objects.filter(pk=documento.subido_por_id).values_list("dni", flat=True)
        if not numero or not dni:
            return "RECHAZADO"
        pagos = self._pagos or PagosHttp()
        valido = pagos.verificar_recibo(numero, self._concepto, dni[0]).valido
        return "VERIFICADO" if valido else "RECHAZADO"
