"""Crea el primer administrador del sistema (decisión del 2026-12-13).

Interactivo, para instalar un entorno nuevo (también producción), con el rol de la aplicación:

    docker compose run --rm backend python manage.py crear_administrador

- Se niega si ya existe un administrador activo (una asignación ADMINISTRADOR vigente de un
  usuario activo): los demás se crean desde la administración de usuarios.
- Pide el DNI, los nombres, los apellidos y el correo; la clave se pide dos veces sin mostrarla
  (`getpass`), se valida con los validadores de Django y solo se guarda su hash.
- Un bloqueo consultivo de transacción evita que dos ejecuciones simultáneas creen dos
  administradores iniciales.
- Queda en la auditoría (`ADMINISTRADOR_INICIAL_CREADO`), sin datos personales ni la clave.
"""

import getpass
from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import connection, transaction

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.compartido.aplicacion.puertos import EventoAuditoria
from modulos.identidad.infraestructura.modelos import AsignacionRol, Rol, Usuario

_BLOQUEO = 7_310_002
INTENTOS = 3


def existe_administrador_activo() -> bool:
    return AsignacionRol.objects.filter(
        rol=Rol.ADMINISTRADOR, vigente=True, usuario__activo=True
    ).exists()


class Command(BaseCommand):
    help = "Crea el primer administrador (solo si no hay ningún administrador activo)."

    def _pedir(self, etiqueta: str, validar: Any = None) -> str:
        for _ in range(INTENTOS):
            valor = input(f"{etiqueta}: ").strip()
            error = "Este campo es obligatorio." if not valor else None
            if not error and validar:
                error = validar(valor)
            if not error:
                return valor
            self.stderr.write(error)
        raise CommandError(f"Demasiados intentos para «{etiqueta}».")

    def _dni(self, valor: str) -> str | None:
        if not (len(valor) == 8 and valor.isdigit()):
            return "El DNI debe tener 8 dígitos."
        if Usuario.objects.filter(dni=valor).exists():
            return "Ya existe un usuario con ese DNI."
        return None

    def _correo(self, valor: str) -> str | None:
        try:
            validate_email(valor)
        except ValidationError:
            return "Escriba un correo válido."
        if Usuario.objects.filter(correo__iexact=valor).exists():
            return "Ya existe un usuario con ese correo."
        return None

    def _clave(self, borrador: Usuario) -> str:
        for _ in range(INTENTOS):
            clave = getpass.getpass("Clave: ")
            if clave != getpass.getpass("Repita la clave: "):
                self.stderr.write("Las claves no coinciden.")
                continue
            try:
                validate_password(clave, borrador)
            except ValidationError as error:
                self.stderr.write(" ".join(error.messages))
                continue
            return clave
        raise CommandError("Demasiados intentos para la clave.")

    def handle(self, *args: Any, **opciones: Any) -> None:
        if existe_administrador_activo():
            raise CommandError(
                "Ya existe un administrador activo. Cree los demás usuarios desde la "
                "administración del sistema."
            )
        datos = {
            "dni": self._pedir("DNI", self._dni),
            "nombres": self._pedir("Nombres"),
            "apellido_paterno": self._pedir("Apellido paterno"),
            "apellido_materno": self._pedir("Apellido materno"),
            "correo": self._pedir("Correo", self._correo),
        }
        clave = self._clave(Usuario(**datos))

        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_BLOQUEO])
            # Se vuelve a comprobar dentro del bloqueo: otra ejecución pudo terminar antes.
            if existe_administrador_activo():
                raise CommandError("Otro proceso ya creó un administrador activo.")
            usuario = Usuario.objects.create_user(password=clave, **datos)
            asignacion = AsignacionRol.objects.create(usuario=usuario, rol=Rol.ADMINISTRADOR)
            AuditorPostgres().registrar(EventoAuditoria(
                accion="ADMINISTRADOR_INICIAL_CREADO",
                entidad="AsignacionRol",
                entidad_id=str(asignacion.pk),
                rol_activo="",
                usuario_id=usuario.pk,
                resumen={"origen": "crear_administrador", "rol": Rol.ADMINISTRADOR.value},
            ))
        self.stdout.write(self.style.SUCCESS("Administrador creado. Ya puede iniciar sesión."))
