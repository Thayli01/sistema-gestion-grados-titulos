from django.urls import path

from .administracion import RevocarAsignacionVista, RolesUsuarioVista, UsuariosVista
from .vistas import LoginVista, LogoutVista, RolActivoVista, SesionVista

urlpatterns = [
    path("auth/login", LoginVista.as_view(), name="auth-login"),
    path("auth/logout", LogoutVista.as_view(), name="auth-logout"),
    path("auth/sesion", SesionVista.as_view(), name="auth-sesion"),
    path("auth/rol-activo", RolActivoVista.as_view(), name="auth-rol-activo"),
    path("admin/usuarios", UsuariosVista.as_view(), name="admin-usuarios"),
    path("admin/usuarios/<uuid:id>/roles", RolesUsuarioVista.as_view(), name="admin-usuario-roles"),
    path(
        "admin/asignaciones-rol/<uuid:id>/revocar", RevocarAsignacionVista.as_view(),
        name="admin-asignacion-revocar",
    ),
]
