"""Comando `crear_administrador` (decisión del 2026-12-13). Requiere PostgreSQL."""

from collections.abc import Iterator
from io import StringIO
from typing import Any

import pytest
from django.core.management import CommandError, call_command

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.identidad.infraestructura.modelos import AsignacionRol, Rol, Usuario

pytestmark = pytest.mark.django_db
CLAVE = "Clave-inicial-segura-789"


def responder(monkeypatch: pytest.MonkeyPatch, entradas: list[str], claves: list[str]) -> None:
    textos: Iterator[str] = iter(entradas)
    secretas: Iterator[str] = iter(claves)
    monkeypatch.setattr("builtins.input", lambda _etiqueta="": next(textos))
    monkeypatch.setattr("getpass.getpass", lambda _etiqueta="": next(secretas))


DATOS = ["41234567", "Inicial", "Administradora", "Ficticia", "inicial@ejemplo.test"]


def test_crea_el_primer_administrador_y_lo_audita(monkeypatch: pytest.MonkeyPatch) -> None:
    responder(monkeypatch, DATOS, [CLAVE, CLAVE])
    salida = StringIO()
    call_command("crear_administrador", stdout=salida)
    usuario = Usuario.objects.get(dni="41234567")
    assert usuario.check_password(CLAVE) and usuario.password != CLAVE
    assert AsignacionRol.objects.get(usuario=usuario).rol == Rol.ADMINISTRADOR
    [registro] = RegistroAuditoria.objects.filter(accion="ADMINISTRADOR_INICIAL_CREADO")
    assert registro.usuario_id == usuario.pk
    assert CLAVE not in str(registro.resumen) and "41234567" not in str(registro.resumen)
    assert CLAVE not in salida.getvalue()


def test_se_niega_si_ya_hay_un_administrador_activo(monkeypatch: pytest.MonkeyPatch) -> None:
    responder(monkeypatch, DATOS, [CLAVE, CLAVE])
    call_command("crear_administrador", stdout=StringIO())
    responder(monkeypatch, ["51234567", *DATOS[1:4], "otra@ejemplo.test"], [CLAVE, CLAVE])
    with pytest.raises(CommandError, match="Ya existe un administrador activo"):
        call_command("crear_administrador")
    assert Usuario.objects.count() == 1


def test_un_administrador_inactivo_o_revocado_no_impide_crear_otro(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    viejo = Usuario.objects.create_user(
        dni="61234567", correo="viejo@ejemplo.test", password=CLAVE, nombres="Viejo",
        apellido_paterno="Ficticio", apellido_materno="Prueba", activo=False,
    )
    AsignacionRol.objects.create(usuario=viejo, rol=Rol.ADMINISTRADOR)
    responder(monkeypatch, DATOS, [CLAVE, CLAVE])
    call_command("crear_administrador", stdout=StringIO())
    assert Usuario.objects.filter(dni="41234567").exists()


@pytest.mark.parametrize(
    ("entradas", "claves", "mensaje"),
    [
        (["123", "123", "123"], [], "DNI"),
        (DATOS, ["Una-clave-larga-1", "Otra-clave-larga-2"] * 3, "clave"),
        (DATOS, ["123", "123"] * 3, "clave"),
    ],
)
def test_valida_las_entradas_y_no_crea_nada_tras_tres_intentos(
    monkeypatch: pytest.MonkeyPatch, entradas: list[str], claves: list[str], mensaje: str,
    capsys: Any,
) -> None:
    responder(monkeypatch, entradas, claves)
    with pytest.raises(CommandError, match=mensaje):
        call_command("crear_administrador", stderr=StringIO())
    assert not Usuario.objects.exists()
