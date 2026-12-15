"""Verificadores externos de los requisitos de bachiller (T068; research R2, R12).

Los inscribe `registro.py` para el reintento genérico del núcleo (`ReintentarVerificacionExterna`):
- `BAC_RECIBO_PAGO`: el número de recibo (`datos.numero_recibo`) se verifica con el servicio de
  pagos para el concepto GRADO_BACHILLER y el DNI del estudiante del expediente.
- `BAC_SITUACION_ACADEMICA`: estudios aprobados según el registro académico.

Si el servicio no responde, el adaptador lanza `ServicioExternoNoDisponible` y el núcleo deja el
documento en NO_DISPONIBLE, para reintentarlo después (quickstart V20).
"""

from modulos.expedientes.aplicacion.puertos import DocumentoDatos
from modulos.expedientes.infraestructura.modelos import IntegranteExpediente
from modulos.integraciones.aplicacion.puertos import Pagos, RegistroAcademico
from modulos.integraciones.infraestructura.academico import RegistroAcademicoHttp
from modulos.integraciones.infraestructura.pagos import PagosHttp

CONCEPTO = "GRADO_BACHILLER"


def _estudiante(documento: DocumentoDatos) -> tuple[str, str]:
    integrante = (
        IntegranteExpediente.objects.select_related("estudiante__usuario")
        .filter(expediente_id=documento.expediente_id)
        .order_by("orden")
        .first()
    )
    if integrante is None:  # pragma: no cover - BACHILLER siempre tiene un integrante
        return "", ""
    return integrante.estudiante.usuario.dni, integrante.estudiante.codigo


class VerificadorReciboPago:
    def __init__(self, pagos: Pagos | None = None) -> None:
        self._pagos = pagos

    def verificar(self, documento: DocumentoDatos) -> str:
        numero = str((documento.datos or {}).get("numero_recibo", "")).strip()
        if not numero:
            return "RECHAZADO"
        dni, _ = _estudiante(documento)
        pagos = self._pagos or PagosHttp()
        return "VERIFICADO" if pagos.verificar_recibo(numero, CONCEPTO, dni).valido else "RECHAZADO"


class VerificadorSituacionAcademica:
    def __init__(self, registro: RegistroAcademico | None = None) -> None:
        self._registro = registro

    def verificar(self, documento: DocumentoDatos) -> str:
        _, codigo = _estudiante(documento)
        registro = self._registro or RegistroAcademicoHttp()
        situacion = registro.situacion(codigo)
        return "VERIFICADO" if situacion and situacion.estudios_aprobados else "RECHAZADO"
