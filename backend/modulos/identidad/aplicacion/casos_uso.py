"""Casos de uso de sesión y rol activo (T034; FR-026b, FR-027; research R3, R10).

La sesión guarda una sola asignación como rol activo. En cada solicitud se comprueba que siga
vigente; si se revocó, la sesión queda sin rol activo. Al iniciar sesión, si el usuario tiene
exactamente una asignación vigente, esa es el rol activo; si tiene varias, elige con
`CambiarRolActivo`. Cada acción queda en la auditoría con el rol activo, sin datos personales
ni credenciales.
"""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from modulos.compartido.aplicacion.puertos import Auditor, EventoAuditoria
from modulos.compartido.dominio.errores import AccesoDenegado, NoAutenticado
from modulos.identidad.dominio.permisos import Asignacion

from .puertos import RepositorioAsignaciones, Sesion, UsuarioSesion, VerificadorCredenciales

ENTIDAD = "Usuario"


@dataclass(frozen=True)
class EstadoSesion:
    usuario: UsuarioSesion
    asignaciones: list[Asignacion]
    rol_activo: Asignacion | None


def _rol(asignacion: Asignacion | None) -> str:
    return asignacion.rol.value if asignacion else ""


class _CasoSesion:
    def __init__(
        self,
        verificador: VerificadorCredenciales,
        asignaciones: RepositorioAsignaciones,
        sesion: Sesion,
        auditor: Auditor,
    ) -> None:
        self.verificador = verificador
        self.asignaciones = asignaciones
        self.sesion = sesion
        self.auditor = auditor

    def _auditar(
        self, accion: str, usuario_id: UUID | None, rol: str, **resumen: object
    ) -> None:
        self.auditor.registrar(
            EventoAuditoria(
                accion=accion,
                entidad=ENTIDAD,
                entidad_id=str(usuario_id) if usuario_id else "",
                rol_activo=rol,
                usuario_id=usuario_id,
                resumen=resumen,
            )
        )

    def _estado_actual(self) -> EstadoSesion:
        """Lee la sesión y valida que el usuario siga activo y el rol activo siga vigente."""
        usuario_id = self.sesion.usuario_id()
        usuario = self.verificador.obtener(usuario_id) if usuario_id else None
        if usuario is None:
            self.sesion.cerrar()
            raise NoAutenticado("Inicie sesión para continuar.")
        vigentes = self.asignaciones.vigentes_de(usuario.id)
        rol_activo_id = self.sesion.rol_activo_id()
        rol_activo = next((a for a in vigentes if a.id == rol_activo_id), None)
        if rol_activo_id is not None and rol_activo is None:
            self.sesion.fijar_rol_activo(None)  # la asignación se revocó
        return EstadoSesion(usuario, vigentes, rol_activo)


class IniciarSesion(_CasoSesion):
    def ejecutar(self, identificador: str, clave: str) -> EstadoSesion:
        verificacion = self.verificador.verificar(identificador, clave)
        usuario = verificacion.usuario
        if usuario is None:
            self._auditar("LOGIN_FALLIDO", verificacion.intento_de, "")
            # Mismo mensaje si falla el usuario, la clave o la cuenta está inactiva.
            raise NoAutenticado(
                "El usuario o la clave no son correctos.", codigo="CREDENCIALES_INVALIDAS"
            )
        vigentes = self.asignaciones.vigentes_de(usuario.id)
        rol_activo = vigentes[0] if len(vigentes) == 1 else None
        self.sesion.iniciar(usuario.id)
        self.sesion.fijar_rol_activo(rol_activo.id if rol_activo else None)
        self._auditar("LOGIN", usuario.id, _rol(rol_activo), asignaciones=len(vigentes))
        return EstadoSesion(usuario, vigentes, rol_activo)


class CerrarSesion(_CasoSesion):
    def ejecutar(self) -> None:
        estado = self._estado_actual()
        self._auditar("LOGOUT", estado.usuario.id, _rol(estado.rol_activo))
        self.sesion.cerrar()


class ConsultarSesion(_CasoSesion):
    def ejecutar(self) -> EstadoSesion:
        return self._estado_actual()


class CambiarRolActivo(_CasoSesion):
    def ejecutar(self, asignacion_id: UUID) -> EstadoSesion:
        estado = self._estado_actual()
        nueva = next((a for a in estado.asignaciones if a.id == asignacion_id), None)
        if nueva is None:
            self._auditar(
                "ACCESO_DENEGADO", estado.usuario.id, _rol(estado.rol_activo),
                accion_solicitada="CAMBIAR_ROL_ACTIVO",
            )
            raise AccesoDenegado(
                "La asignación no le pertenece o no está vigente.", codigo="ROL_NO_ASIGNADO"
            )
        self.sesion.fijar_rol_activo(nueva.id)
        self._auditar(
            "CAMBIO_ROL_ACTIVO", estado.usuario.id, _rol(nueva),
            rol_anterior=_rol(estado.rol_activo),
        )
        return EstadoSesion(estado.usuario, estado.asignaciones, nueva)


class ValidarRolActivo(_CasoSesion):
    """Lo usa la clase de permiso de DRF en cada solicitud (T035): devuelve el rol activo
    vigente o falla con 403, y audita el acceso denegado."""

    def ejecutar(
        self, accion: str, permitido: Callable[[Asignacion], bool]
    ) -> Asignacion:
        estado = self._estado_actual()
        activo = estado.rol_activo
        if activo is None or not permitido(activo):
            self._auditar(
                "ACCESO_DENEGADO", estado.usuario.id, _rol(activo), accion_solicitada=accion
            )
            if activo is None:
                raise AccesoDenegado(
                    "Elija un rol activo para continuar.", codigo="ROL_ACTIVO_REQUERIDO"
                )
            raise AccesoDenegado("El rol activo no tiene permiso para esta acción.")
        return activo
