"""POST /interno/tareas/revisar-plazos (research R16, opción B; demostración temporal).

En servicios sin tareas programadas gratuitas, un programador externo (p. ej. un flujo programado
de GitHub Actions) llama cada hora a esta ruta, que ejecuta el mismo `revisar_plazos` del
`programador`, con su bloqueo consultivo y su registro en `EjecucionTarea`.

- Sin sesión ni CSRF: se autentica solo con la cabecera `X-Token-Tareas`, comparada en tiempo
  constante con TAREAS_INTERNAS_TOKEN.
- Sin TAREAS_INTERNAS_TOKEN, o con un token distinto, responde 404: la ruta no se revela.
- La respuesta solo informa el estado y los contadores, nunca datos de expedientes ni errores.
"""

import hmac

from django.conf import settings
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.compartido.dominio.errores import NoEncontrado
from modulos.expedientes.api.vistas import respuestas
from modulos.plazos.infraestructura.tarea import ejecutar_revision

CABECERA = "X-Token-Tareas"


def token_valido(recibido: str) -> bool:
    esperado = settings.TAREAS_INTERNAS_TOKEN
    return bool(esperado) and hmac.compare_digest(recibido.encode(), esperado.encode())


class RevisarPlazosInternoVista(APIView):
    authentication_classes = ()
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Operación"], request=None, responses=respuestas(200, 404),
        parameters=[OpenApiParameter(CABECERA, str, OpenApiParameter.HEADER, required=True)],
    )
    def post(self, request: Request) -> Response:
        if not token_valido(request.headers.get(CABECERA, "")):
            raise NoEncontrado("La ruta no existe.")
        ejecucion = ejecutar_revision()
        return Response({
            "estado": ejecucion.estado,
            "alertas_registradas": ejecucion.alertas_registradas or 0,
            "notificaciones_creadas": ejecucion.notificaciones_creadas or 0,
        })
