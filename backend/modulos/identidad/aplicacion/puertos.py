"""Puertos de `identidad` (T034; research R2, R3). Los adaptadores están en
`identidad/infraestructura/sesion.py`."""

from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol
from uuid import UUID

from modulos.identidad.dominio.permisos import Asignacion, Rol


@dataclass(frozen=True)
class UsuarioSesion:
    id: UUID
    nombre_completo: str


@dataclass(frozen=True)
class Verificacion:
    """Resultado de verificar credenciales. `intento_de` es el usuario al que correspondía el
    identificador cuando la clave falla o la cuenta está inactiva, para la auditoría; nunca se
    guarda el DNI ni el correo escritos."""

    usuario: UsuarioSesion | None
    intento_de: UUID | None = None


class VerificadorCredenciales(Protocol):
    def verificar(self, identificador: str, clave: str) -> Verificacion:
        """`identificador` es el DNI o el correo. Solo una cuenta activa con la clave correcta
        devuelve `usuario`."""
        ...

    def obtener(self, usuario_id: UUID) -> UsuarioSesion | None:
        """El usuario si existe y está activo."""
        ...


class RepositorioAsignaciones(Protocol):
    def vigentes_de(self, usuario_id: UUID) -> list[Asignacion]: ...


class Sesion(Protocol):
    """La sesión del servidor de la solicitud actual (guardada en PostgreSQL; research R19)."""

    def usuario_id(self) -> UUID | None: ...

    def iniciar(self, usuario_id: UUID) -> None:
        """Inicia la sesión con un identificador nuevo (evita la fijación de sesión)."""
        ...

    def cerrar(self) -> None: ...

    def rol_activo_id(self) -> UUID | None: ...

    def fijar_rol_activo(self, asignacion_id: UUID | None) -> None: ...


# --- Administración de usuarios y roles (T081) --------------------------------------------------
# Los tipos de lectura y de entrada están en `administracion.py`; se importan solo para la
# verificación de tipos, para no crear un ciclo de importación.

if TYPE_CHECKING:
    from .administracion import (
        AsignacionDetalle,
        DatosUsuarioNuevo,
        UsuarioAdmin,
    )


class UnidadTrabajo(Protocol):
    def transaccion(self) -> AbstractContextManager[None]: ...


class ValidadorClave(Protocol):
    def errores(self, clave: str, datos: "DatosUsuarioNuevo") -> list[str]:
        """Mensajes de los validadores de clave configurados; vacía si la clave es válida."""
        ...


class CatalogoAmbito(Protocol):
    def facultad_activa(self, facultad_id: int) -> bool: ...

    def facultad_de_escuela_activa(self, escuela_id: int) -> int | None:
        """La facultad de la escuela si existe y está activa."""
        ...


class RepositorioAdministracion(Protocol):
    def listar(
        self, buscar: str, pagina: int, por_pagina: int
    ) -> tuple[int, list["UsuarioAdmin"]]: ...

    def obtener(self, usuario_id: UUID) -> "UsuarioAdmin | None": ...

    def campos_duplicados(self, dni: str, correo: str) -> dict[str, list[str]]: ...

    def crear_usuario(self, datos: "DatosUsuarioNuevo") -> UUID:
        """Crea el usuario activo y guarda solo el hash de la clave."""
        ...

    def bloquear_usuario(self, usuario_id: UUID) -> "UsuarioAdmin | None": ...

    def existe_asignacion_vigente(
        self, usuario_id: UUID, rol: Rol, facultad_id: int | None, escuela_id: int | None
    ) -> bool: ...

    def codigo_estudiante_en_uso(self, codigo: str) -> bool: ...

    def crear_ficha_estudiante(self, usuario_id: UUID, codigo: str, escuela_id: int) -> None: ...

    def crear_ficha_docente(self, usuario_id: UUID, facultad_id: int) -> None: ...

    def crear_asignacion(
        self, usuario_id: UUID, rol: Rol, facultad_id: int | None, escuela_id: int | None
    ) -> "AsignacionDetalle": ...

    def asignacion(self, asignacion_id: UUID) -> "AsignacionDetalle | None":
        """Lectura sin bloqueo."""
        ...

    def bloquear_asignacion(self, asignacion_id: UUID) -> "AsignacionDetalle | None": ...

    def bloquear_administradores_vigentes(self) -> list[tuple[UUID, UUID]]:
        """(asignación, usuario) de las asignaciones ADMINISTRADOR vigentes de usuarios
        activos, bloqueadas hasta el fin de la transacción."""
        ...

    def revocar(self, asignacion_id: UUID) -> "AsignacionDetalle": ...
