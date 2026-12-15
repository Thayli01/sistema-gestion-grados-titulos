"""Adaptadores de los puertos de `identidad` (T034; research R3, R19)."""

import re
from uuid import UUID

from django.contrib.auth import login, logout
from django.http import HttpRequest

from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.identidad.aplicacion.puertos import UsuarioSesion, Verificacion
from modulos.identidad.dominio.permisos import Asignacion, Rol

from .modelos import AsignacionRol, Usuario

CLAVE_ROL_ACTIVO = "rol_activo_id"
BACKEND = "django.contrib.auth.backends.ModelBackend"


def _usuario_sesion(usuario: Usuario) -> UsuarioSesion:
    return UsuarioSesion(id=usuario.pk, nombre_completo=usuario.get_full_name())


class VerificadorCredencialesDjango:
    def verificar(self, identificador: str, clave: str) -> Verificacion:
        identificador = identificador.strip()
        if re.fullmatch(r"[0-9]{8}", identificador):
            usuario = Usuario.objects.filter(dni=identificador).first()
        else:
            usuario = Usuario.objects.filter(correo__iexact=identificador).first()
        if usuario is None:
            # Calcula un hash igual que con un usuario existente: el tiempo de respuesta no
            # revela si el DNI o el correo están registrados.
            Usuario().set_password(clave)
            return Verificacion(usuario=None)
        if not usuario.check_password(clave) or not usuario.activo:
            return Verificacion(usuario=None, intento_de=usuario.pk)
        return Verificacion(usuario=_usuario_sesion(usuario))

    def obtener(self, usuario_id: UUID) -> UsuarioSesion | None:
        usuario = Usuario.objects.filter(pk=usuario_id, activo=True).first()
        return _usuario_sesion(usuario) if usuario else None


class RepositorioAsignacionesOrm:
    def vigentes_de(self, usuario_id: UUID) -> list[Asignacion]:
        filas = AsignacionRol.objects.filter(usuario_id=usuario_id, vigente=True).order_by(
            "rol", "id"
        )
        return [
            Asignacion(
                id=fila.pk,
                usuario_id=fila.usuario_id,
                rol=Rol(fila.rol),
                facultad_id=fila.facultad_id,
                escuela_id=fila.escuela_id,
                vigente=fila.vigente,
            )
            for fila in filas
        ]


class SesionDjango:
    """La sesión de Django de la solicitud (backend de base de datos; research R19)."""

    def __init__(self, request: HttpRequest) -> None:
        self.request = request

    def usuario_id(self) -> UUID | None:
        usuario = getattr(self.request, "user", None)
        if usuario is None or not usuario.is_authenticated:
            return None
        return UUID(str(usuario.pk))

    def iniciar(self, usuario_id: UUID) -> None:
        # `login` cambia el identificador de la sesión y rota el token CSRF.
        login(self.request, Usuario.objects.get(pk=usuario_id), backend=BACKEND)

    def cerrar(self) -> None:
        logout(self.request)  # borra la sesión del servidor

    def rol_activo_id(self) -> UUID | None:
        valor = self.request.session.get(CLAVE_ROL_ACTIVO)
        return UUID(valor) if valor else None

    def fijar_rol_activo(self, asignacion_id: UUID | None) -> None:
        if asignacion_id is None:
            self.request.session.pop(CLAVE_ROL_ACTIVO, None)
        else:
            self.request.session[CLAVE_ROL_ACTIVO] = str(asignacion_id)


def nombres_de_ambito(
    asignaciones: list[Asignacion],
) -> tuple[dict[int, str], dict[int, str]]:
    """Nombres de las facultades y escuelas de las asignaciones, para mostrar el ámbito."""
    facultades = {a.facultad_id for a in asignaciones if a.facultad_id}
    escuelas = {a.escuela_id for a in asignaciones if a.escuela_id}
    return (
        dict(Facultad.objects.filter(pk__in=facultades).values_list("id", "nombre"))
        if facultades else {},
        dict(EscuelaProfesional.objects.filter(pk__in=escuelas).values_list("id", "nombre"))
        if escuelas else {},
    )
