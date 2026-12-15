from django.urls import path

from . import vistas as v

urlpatterns = [
    path("titulacion/expedientes", v.ExpedientesTitulacionVista.as_view()),
    path("titulacion/docentes", v.DocentesVista.as_view()),
    path("titulacion/<uuid:id>/proyecto", v.ProyectoVista.as_view()),
    path("titulacion/<uuid:id>/jurado", v.JuradoVista.as_view()),
    path("titulacion/<uuid:id>/sustentaciones", v.SustentacionesVista.as_view()),
    path("titulacion/sustentaciones/<uuid:id>/publicar", v.PublicarVista.as_view()),
    path("titulacion/sustentaciones/<uuid:id>/suspender", v.SuspenderVista.as_view()),
    path("titulacion/sustentaciones/<uuid:id>/calificaciones", v.CalificacionesVista.as_view()),
    path("titulacion/sustentaciones/<uuid:id>/cerrar", v.CerrarVista.as_view()),
    path("titulacion/<uuid:id>/tramite-titulo", v.TramiteTituloVista.as_view()),
    path("titulacion/<uuid:id>/solicitudes-cambio", v.SolicitudesCambioVista.as_view()),
    path("titulacion/<uuid:id>/originalidad", v.OriginalidadVista.as_view()),
    path("titulacion/<uuid:id>/retiros", v.RetirosVista.as_view()),
    path("titulacion/retiros/<uuid:id>/resolucion", v.ResolucionRetiroVista.as_view()),
]
