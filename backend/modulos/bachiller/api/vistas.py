"""POST /bachiller/solicitudes (T070; contracts/api-sistema.yaml, etiqueta Bachiller)."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.expedientes.api.vistas import actor, detalle, respuestas
from modulos.expedientes.aplicacion.casos_uso import CrearExpediente
from modulos.expedientes.infraestructura.composicion import caso
from modulos.expedientes.infraestructura.repositorios import UnidadTrabajoDjango
from modulos.identidad.dominio.permisos import Accion
from modulos.integraciones.infraestructura.academico import RegistroAcademicoHttp

from ..aplicacion.casos_uso import CrearSolicitudBachiller
from ..infraestructura.estudiantes import EstudiantesBachillerOrm


class SolicitudesVista(APIView):
    accion = Accion.CREAR_EXPEDIENTE

    @extend_schema(tags=["Bachiller"], request=None, responses=respuestas(201, 400, 403, 409, 503))
    def post(self, request: Request) -> Response:
        creado = CrearSolicitudBachiller(
            EstudiantesBachillerOrm(),
            RegistroAcademicoHttp(),
            UnidadTrabajoDjango(),
            caso(CrearExpediente).ejecutar,
        ).ejecutar(actor(request))
        return detalle(request, creado.id, status.HTTP_201_CREATED)
