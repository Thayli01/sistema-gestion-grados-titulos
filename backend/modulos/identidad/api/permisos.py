"""Clase de permiso de DRF por rol activo (T035; research R3, R4).

Es la clase por defecto de todas las vistas (`DEFAULT_PERMISSION_CLASSES`). En cada solicitud:
1. sin sesión → 401 (`NO_AUTENTICADO`);
2. sin rol activo, o con un rol activo ya no vigente → 403 (`ROL_ACTIVO_REQUERIDO`), auditado;
3. si la vista declara `accion`, el rol activo debe tenerla en el mapa de `dominio/permisos.py`
   → si no, 403 (`ACCESO_DENEGADO`), auditado.

El rol activo validado queda en `request.asignacion_activa` para los casos de uso, que evalúan
además el ámbito del expediente (`permisos.puede(..., expediente)`).
"""

from typing import Any

from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from modulos.identidad.aplicacion.casos_uso import ValidarRolActivo
from modulos.identidad.dominio.permisos import Accion, Asignacion, puede

from .dependencias import caso


class PermisoRolActivo(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        if not (request.user and request.user.is_authenticated):
            raise NotAuthenticated()
        accion: Accion | None = getattr(view, "accion", None)

        def permitido(asignacion: Asignacion) -> bool:
            return accion is None or puede(asignacion, accion)

        nombre = accion.value if accion else type(view).__name__
        request.asignacion_activa = caso(ValidarRolActivo, request._request).ejecutar(
            nombre, permitido
        )
        return True


class SoloSesion(BasePermission):
    """Exige sesión pero no rol activo: para consultar la sesión, elegir el rol y salir."""

    def has_permission(self, request: Request, view: Any) -> bool:
        if not (request.user and request.user.is_authenticated):
            raise NotAuthenticated()
        return True
