"""URL raíz del contenedor `mock-servicios` (T050): solo los servicios simulados, en /mock/v1/.
El backend usa `config.urls` y nunca expone estas rutas."""

from django.urls import include, path

urlpatterns = [path("mock/v1/", include("modulos.mock_servicios.urls"))]
