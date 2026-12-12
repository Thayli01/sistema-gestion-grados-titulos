"""Modelos de identidad (T032; data-model §1). Requiere PostgreSQL."""

import pytest
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction

from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.identidad.infraestructura.modelos import (
    AsignacionRol,
    Docente,
    Estudiante,
    Rol,
    Usuario,
)

pytestmark = pytest.mark.django_db

CLAVE = "clave-ficticia-de-prueba"


def crear_usuario(dni: str = "12345678", correo: str = "ana@ejemplo.test", **campos) -> Usuario:
    datos = {"nombres": "Ana", "apellido_paterno": "Pérez", "apellido_materno": "Quispe"}
    datos.update(campos)
    return Usuario.objects.create_user(dni=dni, correo=correo, password=CLAVE, **datos)


@pytest.fixture
def escuela() -> EscuelaProfesional:
    facultad = Facultad.objects.create(codigo="FIC", nombre="Facultad Ficticia")
    return EscuelaProfesional.objects.create(facultad=facultad, codigo="EF1", nombre="Escuela 1")


def test_usuario_es_el_modelo_de_django_y_sesiones_en_postgresql() -> None:
    assert get_user_model() is Usuario
    assert settings.AUTH_USER_MODEL == "identidad.Usuario"
    assert settings.SESSION_ENGINE == "django.contrib.sessions.backends.db"


def test_crea_usuario_con_clave_cifrada_y_correo_normalizado() -> None:
    usuario = crear_usuario(correo="Ana@Ejemplo.TEST")
    assert usuario.correo == "ana@ejemplo.test"
    assert usuario.check_password(CLAVE)
    assert usuario.password != CLAVE
    assert usuario.is_active


@pytest.mark.parametrize("dni", ["1234567", "123456789", "1234567a"])
def test_dni_invalido_se_rechaza_en_la_validacion(dni: str) -> None:
    with pytest.raises(ValidationError):
        crear_usuario(dni=dni)


def test_dni_invalido_se_rechaza_en_la_base() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.bulk_create(
            [Usuario(dni="12AB5678", correo="x@ejemplo.test", nombres="X",
                     apellido_paterno="Y", apellido_materno="Z")]
        )


def test_dni_y_correo_son_unicos_sin_distinguir_mayusculas() -> None:
    crear_usuario()
    with pytest.raises(ValidationError):
        crear_usuario(correo="otro@ejemplo.test")  # mismo DNI
    with pytest.raises(IntegrityError), transaction.atomic():
        Usuario.objects.bulk_create(
            [Usuario(dni="87654321", correo="ANA@ejemplo.test", nombres="B",
                     apellido_paterno="C", apellido_materno="D")]
        )


def test_usuario_inactivo_no_puede_autenticarse() -> None:
    usuario = crear_usuario()
    assert authenticate(username="12345678", password=CLAVE) == usuario
    usuario.activo = False
    usuario.save()
    assert authenticate(username="12345678", password=CLAVE) is None


@pytest.mark.parametrize("rol", [Rol.DECANO, Rol.MESA_PARTES, Rol.PERSONAL_ADMINISTRATIVO,
                                 Rol.COMISION_DICTAMINADORA])
def test_roles_de_facultad_exigen_facultad(rol: Rol) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        AsignacionRol.objects.create(usuario=crear_usuario(), rol=rol)


@pytest.mark.parametrize("rol", [Rol.DIRECTOR_ESCUELA, Rol.ESTUDIANTE])
def test_roles_de_escuela_exigen_escuela(rol: Rol) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        AsignacionRol.objects.create(usuario=crear_usuario(), rol=rol)


def test_rol_desconocido_se_rechaza_en_la_base() -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        AsignacionRol.objects.create(usuario=crear_usuario(), rol="SUPERUSUARIO")


def test_varias_asignaciones_incluida_mesa_partes_y_personal_administrativo(
    escuela: EscuelaProfesional,
) -> None:
    usuario = crear_usuario()
    for rol in (Rol.MESA_PARTES, Rol.PERSONAL_ADMINISTRATIVO):
        AsignacionRol.objects.create(usuario=usuario, rol=rol, facultad=escuela.facultad)
    AsignacionRol.objects.create(usuario=usuario, rol=Rol.ASESOR)  # sin ámbito fijo
    AsignacionRol.objects.create(usuario=usuario, rol=Rol.UNIDAD_CGT)  # institucional
    assert usuario.asignaciones.count() == 4


def test_estudiante_y_docente(escuela: EscuelaProfesional) -> None:
    estudiante = Estudiante.objects.create(
        usuario=crear_usuario(), codigo="27000001", escuela=escuela
    )
    docente = Docente.objects.create(
        usuario=crear_usuario(dni="87654321", correo="doc@ejemplo.test"),
        facultad=escuela.facultad,
    )
    assert estudiante.usuario.estudiante == estudiante
    assert docente.usuario.docente == docente


def test_docente_no_guarda_condicion_categoria_ni_antiguedad() -> None:
    columnas = {
        c.name
        for c in connection.introspection.get_table_description(
            connection.cursor(), Docente._meta.db_table
        )
    }
    assert columnas == {"usuario_id", "facultad_id"}
