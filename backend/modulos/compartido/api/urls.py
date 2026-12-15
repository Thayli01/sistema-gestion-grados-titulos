from django.urls import path

from . import tareas

urlpatterns = [
    path("admin/tareas/<str:tarea>/ultima-ejecucion", tareas.UltimaEjecucionVista.as_view()),
]
