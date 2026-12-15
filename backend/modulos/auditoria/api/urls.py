from django.urls import path

from .vistas import AuditoriaVista

urlpatterns = [path("auditoria", AuditoriaVista.as_view(), name="auditoria")]
