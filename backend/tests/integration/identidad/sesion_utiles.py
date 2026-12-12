"""Ayudas de las pruebas de sesión (T018, T019): obtienen el token CSRF e inician sesión como
el frontend."""

from typing import Any

from rest_framework.test import APIClient

from modulos.identidad.infraestructura.modelos import Usuario

CLAVE = "Clave-de-prueba-123"


def token_csrf(cliente: APIClient) -> str:
    """Obtiene la cookie `csrftoken` como lo hace el frontend: GET /auth/sesion."""
    cliente.get("/api/v1/auth/sesion")
    return str(cliente.cookies["csrftoken"].value)


def iniciar_sesion(cliente: APIClient, usuario: Usuario, clave: str = CLAVE, **extra: Any):
    return cliente.post(
        "/api/v1/auth/login", {"usuario": usuario.dni, "clave": clave}, format="json",
        HTTP_X_CSRFTOKEN=token_csrf(cliente), **extra,
    )
