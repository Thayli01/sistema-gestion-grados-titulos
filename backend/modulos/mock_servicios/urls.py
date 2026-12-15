from django.urls import path

from . import vistas

urlpatterns = [
    path("registro-academico/estudiantes/<str:codigo>", vistas.estudiante),
    path("pagos/recibos/<str:numero>", vistas.recibo),
    path("personal/docentes/<str:dni>", vistas.docente),
    path("originalidad/analisis", vistas.originalidad),
]
