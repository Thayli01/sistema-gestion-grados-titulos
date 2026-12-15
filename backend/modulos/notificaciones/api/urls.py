from django.urls import path

from . import vistas

urlpatterns = [
    path("notificaciones", vistas.NotificacionesVista.as_view()),
    path("notificaciones/<uuid:id>/leer", vistas.LeerNotificacionVista.as_view()),
]
