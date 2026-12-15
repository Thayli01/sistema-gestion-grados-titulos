"""Servicios simulados de registro académico, pagos, personal docente y originalidad (T050,
T065, T100; contracts/mock-servicios.yaml).

Se ejecutan en el contenedor `mock-servicios`, con su propia configuración de URL
(`config.urls_mock`); el backend nunca expone `/mock/v1`. No usan base de datos.

- Autenticación: cabecera `X-Api-Key` igual a MOCK_SERVICIOS_API_KEY (comparación en tiempo
  constante). Sin clave configurada, el servicio rechaza todas las solicitudes.
- `?simular_error=503` responde 503; `?simular_demora_ms=N` (hasta 10 000) espera antes de
  responder.
- No registra URL ni cuerpos: la ruta puede llevar un DNI.
"""

import hashlib
import hmac
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .datos import CONCEPTOS, DOCENTES, ESTUDIANTES, RECIBOS

DEMORA_MAXIMA_MS = 10_000
Vista = Callable[..., JsonResponse]


def _error(estado: int, codigo: str, mensaje: str) -> JsonResponse:
    return JsonResponse({"codigo": codigo, "mensaje": mensaje}, status=estado)


def servicio_simulado(vista: Vista) -> Vista:
    @wraps(vista)
    def envoltura(request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        esperada = settings.MOCK_SERVICIOS_API_KEY
        recibida = request.headers.get("X-Api-Key", "")
        if not esperada or not hmac.compare_digest(recibida.encode(), esperada.encode()):
            return _error(401, "NO_AUTENTICADO", "Clave de API ausente o incorrecta.")
        demora = request.GET.get("simular_demora_ms")
        if demora:
            if not demora.isdigit():
                return _error(400, "DATOS_INVALIDOS", "simular_demora_ms debe ser un entero.")
            time.sleep(min(int(demora), DEMORA_MAXIMA_MS) / 1000)
        simulado = request.GET.get("simular_error")
        if simulado:
            if simulado != "503":
                return _error(400, "DATOS_INVALIDOS", "simular_error solo admite 503.")
            return _error(503, "SERVICIO_NO_DISPONIBLE", "Servicio no disponible (simulado).")
        return vista(request, *args, **kwargs)

    return envoltura


@require_GET
@servicio_simulado
def estudiante(request: HttpRequest, codigo: str) -> JsonResponse:
    datos = ESTUDIANTES.get(codigo)
    if datos is None:
        return _error(404, "NO_ENCONTRADO", "El estudiante no existe.")
    return JsonResponse(datos)


@require_GET
@servicio_simulado
def recibo(request: HttpRequest, numero: str) -> JsonResponse:
    concepto = request.GET.get("concepto", "")
    dni = request.GET.get("dni", "")
    if concepto not in CONCEPTOS or not dni:
        return _error(400, "DATOS_INVALIDOS", "Indique un concepto válido y el DNI.")
    datos = RECIBOS.get(numero)
    motivo = None
    if datos is None:
        motivo = "El recibo no existe."
    elif datos["dni"] != dni:
        motivo = "El recibo no corresponde a este DNI."
    elif datos["concepto"] != concepto:
        motivo = "El recibo es de otro concepto."
    return JsonResponse(
        {
            "numero": numero,
            "valido": motivo is None,
            "concepto": concepto,
            "monto": datos["monto"] if datos else 0,
            "fecha_pago": datos["fecha_pago"] if datos else None,
            "motivo_rechazo": motivo,
        }
    )


@require_GET
@servicio_simulado
def docente(request: HttpRequest, dni: str) -> JsonResponse:
    datos = DOCENTES.get(dni)
    if datos is None:
        return _error(404, "NO_ENCONTRADO", "El docente no existe.")
    return JsonResponse(datos)


TRABAJOS = frozenset({"PROYECTO_TESIS", "TESIS"})


@csrf_exempt
@require_POST
@servicio_simulado
def originalidad(request: HttpRequest) -> JsonResponse:
    """Análisis simulado: el porcentaje se deriva del contenido (mismo archivo, mismo resultado).
    Es un dato ficticio; no representa ningún análisis real."""
    archivo = request.FILES.get("archivo")
    tipo = request.POST.get("tipo_trabajo", "")
    if archivo is None or tipo not in TRABAJOS:
        return _error(400, "DATOS_INVALIDOS", "Adjunte el archivo e indique el tipo de trabajo.")
    huella = hashlib.sha256(archivo.read()).hexdigest()
    analisis_id = f"ORI-{huella[:12].upper()}"
    return JsonResponse(
        {
            "analisis_id": analisis_id,
            "porcentaje_similitud": int(huella[:4], 16) % 3000 / 100,
            "constancia_url": f"https://originalidad.simulado.invalid/constancias/{analisis_id}",
        }
    )
