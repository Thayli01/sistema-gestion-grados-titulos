from django.urls import path

from .vistas import CatalogoVista, ElementoCatalogoVista

urlpatterns = [
    path("admin/catalogos/<str:catalogo>", CatalogoVista.as_view(), name="admin-catalogo"),
    path(
        "admin/catalogos/<str:catalogo>/<str:id>",
        ElementoCatalogoVista.as_view(),
        name="admin-catalogo-elemento",
    ),
]
