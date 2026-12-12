"""Datos ficticios para las pruebas de sesión y rol activo (T018, T019)."""

from collections.abc import Callable
from typing import Any

import pytest
from rest_framework.test import APIClient

from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.identidad.infraestructura.modelos import AsignacionRol, Rol, Usuario

from .sesion_utiles import CLAVE


@pytest.fixture
def facultad(db: Any) -> Facultad:
    return Facultad.objects.create(codigo="FIC", nombre="Facultad Ficticia de Ingeniería")


@pytest.fixture
def escuela(facultad: Facultad) -> EscuelaProfesional:
    return EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EPF", nombre="Escuela Profesional Ficticia"
    )


@pytest.fixture
def crear_usuario(db: Any) -> Callable[..., Usuario]:
    contador = iter(range(10_000_000, 99_999_999))

    def crear(*asignaciones: dict[str, Any], activo: bool = True) -> Usuario:
        n = next(contador)
        usuario = Usuario.objects.create_user(
            dni=f"{n:08d}", correo=f"persona{n}@ejemplo.test", password=CLAVE,
            nombres="Persona", apellido_paterno="Ficticia", apellido_materno="Prueba",
            activo=activo,
        )
        for datos in asignaciones:
            AsignacionRol.objects.create(usuario=usuario, **datos)
        return usuario

    return crear


@pytest.fixture
def mesa_y_personal(
    crear_usuario: Callable[..., Usuario], facultad: Facultad
) -> Usuario:
    """Una persona con los roles Mesa de Partes y Personal administrativo (FR-026b)."""
    return crear_usuario(
        {"rol": Rol.MESA_PARTES, "facultad": facultad},
        {"rol": Rol.PERSONAL_ADMINISTRATIVO, "facultad": facultad},
    )


@pytest.fixture
def cliente() -> APIClient:
    """Cliente que exige CSRF como el navegador real."""
    return APIClient(enforce_csrf_checks=True)

