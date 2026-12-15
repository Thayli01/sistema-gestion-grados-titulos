from django.urls import path

from . import interno

urlpatterns = [
    path("interno/tareas/revisar-plazos", interno.RevisarPlazosInternoVista.as_view()),
]
