from django.urls import path

from .mesa_partes import PendientesVista, RecepcionesVista
from .vistas import (
    ArchivoVista,
    AuditoriaExpedienteVista,
    BandejaVista,
    DecisionesVista,
    DetalleVista,
    DocumentosVista,
    EnviarVista,
    HistorialVista,
    LevantarVista,
    ObservacionesVista,
    ReintentarVista,
    TransicionesVista,
)

urlpatterns = [
    path("expedientes", BandejaVista.as_view(), name="expedientes"),
    path("expedientes/<uuid:id>", DetalleVista.as_view(), name="expediente"),
    path("expedientes/<uuid:id>/enviar", EnviarVista.as_view(), name="expediente-enviar"),
    path("expedientes/<uuid:id>/documentos", DocumentosVista.as_view(),
         name="expediente-documentos"),
    path("documentos/<uuid:id>/archivo", ArchivoVista.as_view(), name="documento-archivo"),
    path("documentos/<uuid:id>/reintentar-verificacion", ReintentarVista.as_view(),
         name="documento-reintentar"),
    path("expedientes/<uuid:id>/transiciones", TransicionesVista.as_view(),
         name="expediente-transiciones"),
    path("expedientes/<uuid:id>/observaciones", ObservacionesVista.as_view(),
         name="expediente-observaciones"),
    path("observaciones/<uuid:id>/levantar", LevantarVista.as_view(),
         name="observacion-levantar"),
    path("expedientes/<uuid:id>/decisiones", DecisionesVista.as_view(),
         name="expediente-decisiones"),
    path("expedientes/<uuid:id>/historial", HistorialVista.as_view(),
         name="expediente-historial"),
    path("expedientes/<uuid:id>/auditoria", AuditoriaExpedienteVista.as_view(),
         name="expediente-auditoria"),
    path("mesa-partes/pendientes", PendientesVista.as_view(), name="mesa-partes-pendientes"),
    path("mesa-partes/recepciones", RecepcionesVista.as_view(), name="mesa-partes-recepciones"),
]
