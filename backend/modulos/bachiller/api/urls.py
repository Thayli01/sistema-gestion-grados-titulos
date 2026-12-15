from django.urls import path

from .vistas import SolicitudesVista

urlpatterns = [
    path("bachiller/solicitudes", SolicitudesVista.as_view(), name="bachiller-solicitudes")
]
