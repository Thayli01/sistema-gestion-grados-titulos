"""URL raíz.

Toda la API cuelga de /api/v1/. La documentación generada (/api/docs/) solo existe con
ENTORNO=desarrollo (research R15). Cada módulo agrega aquí sus rutas en su propia tarea.
"""

from django.conf import settings
from django.urls import URLPattern, URLResolver, include, path

from modulos.compartido.api import salud

urlpatterns_api_v1: list[URLPattern | URLResolver] = [
    # Comprobaciones de salud (T173; research R19): públicas, sin sesión ni auditoría.
    path("salud", salud.SaludVista.as_view(), name="salud"),
    path("salud/proceso", salud.SaludProcesoVista.as_view(), name="salud-proceso"),
    path("", include("modulos.identidad.api.urls")),
    path("", include("modulos.expedientes.api.urls")),
    path("", include("modulos.catalogos.api.urls")),
    path("", include("modulos.bachiller.api.urls")),
    path("", include("modulos.titulacion.api.urls")),
    path("", include("modulos.notificaciones.api.urls")),
    path("", include("modulos.compartido.api.urls")),
    path("", include("modulos.auditoria.api.urls")),
    path("", include("modulos.plazos.api.urls")),
]

urlpatterns = [
    path("api/v1/", include((urlpatterns_api_v1, "api"), namespace="v1")),
]

if settings.ENTORNO == "desarrollo":
    from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

    urlpatterns += [
        path("api/docs/esquema/", SpectacularAPIView.as_view(), name="esquema-api"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="esquema-api"), name="docs-api"),
    ]
