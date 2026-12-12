"""Puertos de `identidad` (T034; research R2, R3). Los adaptadores están en
`identidad/infraestructura/sesion.py`."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from modulos.identidad.dominio.permisos import Asignacion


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
