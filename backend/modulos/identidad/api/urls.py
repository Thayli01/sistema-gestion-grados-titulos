from django.urls import path

from .vistas import LoginVista, LogoutVista, RolActivoVista, SesionVista

urlpatterns = [
    path("auth/login", LoginVista.as_view(), name="auth-login"),
    path("auth/logout", LogoutVista.as_view(), name="auth-logout"),
    path("auth/sesion", SesionVista.as_view(), name="auth-sesion"),
    path("auth/rol-activo", RolActivoVista.as_view(), name="auth-rol-activo"),
]
