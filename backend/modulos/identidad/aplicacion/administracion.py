"""Administración de usuarios y roles (T081; US2; FR-026, FR-026b, FR-027; data-model §1).

Casos de uso: `ListarUsuarios`, `CrearUsuario`, `AsignarRol` y `RevocarRol`. Solo los ejecuta un
rol activo con `ADMINISTRAR_USUARIOS` (hoy, ADMINISTRADOR) y cada operación queda auditada con
ese rol, sin datos personales ni la clave.

Reglas aprobadas el 2026-12-13 (primer ciclo funcional):
- La clave inicial la escribe el administrador; se valida con los validadores de Django y solo se
  guarda su hash. Nunca se devuelve ni se audita.
- Ámbito obligatorio por rol: facultad para DECANO, MESA_PARTES, PERSONAL_ADMINISTRATIVO y
  COMISION_DICTAMINADORA; escuela para DIRECTOR_ESCUELA y ESTUDIANTE; ninguno para ASESOR, JURADO,
  UNIDAD_CGT y ADMINISTRADOR. Un campo de ámbito que el rol no usa se rechaza.
- ESTUDIANTE exige la ficha de estudiante (código y escuela) y ASESOR o JURADO la de docente
  (facultad). Se registran a mano y **no están verificados** con el registro académico ni con el
  servicio de personal docente: esa verificación llega con los servicios simulados.
- Revocar marca la asignación como no vigente, sin borrarla. Nunca se revoca la última asignación
  ADMINISTRADOR vigente de un usuario activo; un administrador puede revocar la suya solo si
  queda otro. Las asignaciones ADMINISTRADOR vigentes se bloquean antes de contar, así dos
  revocaciones simultáneas no dejan el sistema sin administrador.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar
from uuid import UUID

from modulos.compartido.aplicacion.puertos import Auditor, EventoAuditoria
from modulos.compartido.dominio.errores import (
    Conflicto,
    NoEncontrado,
    ReglaNegocioViolada,
)
from modulos.identidad.dominio.permisos import (
    ROLES_POR_FACULTAD,
    Accion,
    Asignacion,
    Rol,
    exigir,
)

from .puertos import (
    CatalogoAmbito,
    RepositorioAdministracion,
    UnidadTrabajo,
    ValidadorClave,
)

POR_PAGINA = 20
ROLES_CON_ESCUELA = frozenset({Rol.DIRECTOR_ESCUELA, Rol.ESTUDIANTE})
ROLES_DOCENTES = frozenset({Rol.ASESOR, Rol.JURADO})
_DNI = re.compile(r"[0-9]{8}")
_CODIGO_ESTUDIANTE = re.compile(r"[A-Za-z0-9-]{1,20}")

R = TypeVar("R")


# --- Modelos de lectura y de entrada ------------------------------------------------------------

@dataclass(frozen=True)
class AsignacionDetalle:
    id: UUID
    usuario_id: UUID
    rol: Rol
    facultad_id: int | None
    facultad_nombre: str | None
    escuela_id: int | None
    escuela_nombre: str | None
    vigente: bool


@dataclass(frozen=True)
class PerfilEstudiante:
    codigo: str
    escuela_id: int
    escuela_nombre: str


@dataclass(frozen=True)
class PerfilDocente:
    facultad_id: int
    facultad_nombre: str


@dataclass(frozen=True)
class UsuarioAdmin:
    id: UUID
    dni: str
    nombres: str
    apellido_paterno: str
    apellido_materno: str
    correo: str
    activo: bool
    asignaciones: list[AsignacionDetalle] = field(default_factory=list)
    estudiante: PerfilEstudiante | None = None
    docente: PerfilDocente | None = None


@dataclass(frozen=True)
class DatosUsuarioNuevo:
    dni: str
    nombres: str
    apellido_paterno: str
    apellido_materno: str
    correo: str
    clave: str


@dataclass(frozen=True)
class SolicitudAsignacion:
    rol: Rol
    facultad_id: int | None = None
    escuela_id: int | None = None
    codigo_estudiante: str | None = None


@dataclass(frozen=True)
class PaginaUsuarios:
    total: int
    resultados: list[UsuarioAdmin]


# --- Base -------------------------------------------------------------------------------------

def _invalido(campos: dict[str, list[str]]) -> ReglaNegocioViolada:
    return ReglaNegocioViolada(
        "Revise los datos indicados.", codigo="DATOS_INVALIDOS", campos=campos
    )


class _CasoAdministracion:
    def __init__(
        self,
        repositorio: RepositorioAdministracion,
        catalogo: CatalogoAmbito,
        validador_clave: ValidadorClave,
        unidad_trabajo: UnidadTrabajo,
        auditor: Auditor,
    ) -> None:
        self.repositorio = repositorio
        self.catalogo = catalogo
        self.validador_clave = validador_clave
        self.unidad_trabajo = unidad_trabajo
        self.auditor = auditor

    def _en_transaccion(self, operar: Callable[[], R]) -> R:
        with self.unidad_trabajo.transaccion():
            return operar()

    def _auditar(
        self, actor: Asignacion, accion: str, entidad: str, entidad_id: UUID, **resumen: Any
    ) -> None:
        self.auditor.registrar(
            EventoAuditoria(
                accion=accion,
                entidad=entidad,
                entidad_id=str(entidad_id),
                rol_activo=actor.rol.value,
                usuario_id=actor.usuario_id,
                resumen=resumen,
            )
        )


# --- Casos de uso -----------------------------------------------------------------------------

class ListarUsuarios(_CasoAdministracion):
    def ejecutar(self, actor: Asignacion, buscar: str = "", pagina: int = 1) -> PaginaUsuarios:
        exigir(actor, Accion.ADMINISTRAR_USUARIOS)
        total, filas = self.repositorio.listar(buscar.strip(), max(pagina, 1), POR_PAGINA)
        return PaginaUsuarios(total, filas)


class CrearUsuario(_CasoAdministracion):
    def ejecutar(self, actor: Asignacion, datos: DatosUsuarioNuevo) -> UsuarioAdmin:
        exigir(actor, Accion.ADMINISTRAR_USUARIOS)
        datos = DatosUsuarioNuevo(
            dni=datos.dni.strip(),
            nombres=datos.nombres.strip(),
            apellido_paterno=datos.apellido_paterno.strip(),
            apellido_materno=datos.apellido_materno.strip(),
            correo=datos.correo.strip(),
            clave=datos.clave,
        )
        campos: dict[str, list[str]] = {}
        if not _DNI.fullmatch(datos.dni):
            campos["dni"] = ["El DNI debe tener 8 dígitos."]
        for nombre in ("nombres", "apellido_paterno", "apellido_materno", "correo"):
            if not getattr(datos, nombre):
                campos[nombre] = ["Este campo es obligatorio."]
        errores_clave = self.validador_clave.errores(datos.clave, datos)
        if errores_clave:
            campos["clave"] = errores_clave
        if campos:
            raise _invalido(campos)

        def operar() -> UsuarioAdmin:
            duplicados = self.repositorio.campos_duplicados(datos.dni, datos.correo)
            if duplicados:
                raise _invalido(duplicados)
            usuario_id = self.repositorio.crear_usuario(datos)
            self._auditar(actor, "USUARIO_CREADO", "Usuario", usuario_id)
            return self._obtener(usuario_id)

        return self._en_transaccion(operar)

    def _obtener(self, usuario_id: UUID) -> UsuarioAdmin:
        usuario = self.repositorio.obtener(usuario_id)
        if usuario is None:  # pragma: no cover - recién creado en la misma transacción
            raise NoEncontrado("El usuario no existe.")
        return usuario


class AsignarRol(_CasoAdministracion):
    def ejecutar(
        self, actor: Asignacion, usuario_id: UUID, solicitud: SolicitudAsignacion
    ) -> AsignacionDetalle:
        exigir(actor, Accion.ADMINISTRAR_USUARIOS)
        self._validar_ambito(solicitud)

        def operar() -> AsignacionDetalle:
            usuario = self.repositorio.bloquear_usuario(usuario_id)
            if usuario is None:
                raise NoEncontrado("El usuario no existe.")
            perfil: str | None = None
            if solicitud.rol is Rol.ESTUDIANTE:
                perfil = self._preparar_estudiante(usuario, solicitud)
            elif solicitud.rol in ROLES_DOCENTES:
                perfil = self._preparar_docente(usuario, solicitud)
            facultad_id = (
                solicitud.facultad_id if solicitud.rol in ROLES_POR_FACULTAD else None
            )
            escuela_id = solicitud.escuela_id if solicitud.rol in ROLES_CON_ESCUELA else None
            if self.repositorio.existe_asignacion_vigente(
                usuario_id, solicitud.rol, facultad_id, escuela_id
            ):
                raise Conflicto(
                    "El usuario ya tiene ese rol vigente con el mismo ámbito.",
                    codigo="ASIGNACION_DUPLICADA",
                )
            asignacion = self.repositorio.crear_asignacion(
                usuario_id, solicitud.rol, facultad_id, escuela_id
            )
            resumen: dict[str, Any] = {
                "usuario_asignado": str(usuario_id),
                "rol": solicitud.rol.value,
                "facultad_id": facultad_id,
                "escuela_id": escuela_id,
            }
            if perfil:
                resumen["ficha_registrada"] = perfil
                resumen["ficha_verificada"] = False
            self._auditar(actor, "ROL_ASIGNADO", "AsignacionRol", asignacion.id, **resumen)
            return asignacion

        return self._en_transaccion(operar)

    def _validar_ambito(self, solicitud: SolicitudAsignacion) -> None:
        rol = solicitud.rol
        campos: dict[str, list[str]] = {}
        usa_facultad = rol in ROLES_POR_FACULTAD or rol in ROLES_DOCENTES
        if rol in ROLES_POR_FACULTAD and solicitud.facultad_id is None:
            campos["facultad_id"] = ["Este rol exige una facultad."]
        if rol in ROLES_CON_ESCUELA and solicitud.escuela_id is None:
            campos["escuela_id"] = ["Este rol exige una escuela profesional."]
        if solicitud.facultad_id is not None and not usa_facultad:
            campos["facultad_id"] = ["Este rol no tiene facultad."]
        if solicitud.escuela_id is not None and rol not in ROLES_CON_ESCUELA:
            campos["escuela_id"] = ["Este rol no tiene escuela profesional."]
        if solicitud.codigo_estudiante is not None and rol is not Rol.ESTUDIANTE:
            campos["codigo_estudiante"] = ["Solo el rol Estudiante tiene código de estudiante."]
        if (
            solicitud.codigo_estudiante is not None
            and not _CODIGO_ESTUDIANTE.fullmatch(solicitud.codigo_estudiante)
        ):
            campos["codigo_estudiante"] = [
                "Use de 1 a 20 letras, dígitos o guiones."
            ]
        if "facultad_id" not in campos and solicitud.facultad_id is not None:
            if not self.catalogo.facultad_activa(solicitud.facultad_id):
                campos["facultad_id"] = ["La facultad no existe o no está activa."]
        if "escuela_id" not in campos and solicitud.escuela_id is not None:
            if self.catalogo.facultad_de_escuela_activa(solicitud.escuela_id) is None:
                campos["escuela_id"] = ["La escuela no existe o no está activa."]
        if campos:
            raise _invalido(campos)

    def _preparar_estudiante(
        self, usuario: UsuarioAdmin, solicitud: SolicitudAsignacion
    ) -> str | None:
        assert solicitud.escuela_id is not None
        ficha = usuario.estudiante
        codigo = solicitud.codigo_estudiante
        if ficha is not None:
            campos: dict[str, list[str]] = {}
            if ficha.escuela_id != solicitud.escuela_id:
                campos["escuela_id"] = [
                    "El estudiante ya está registrado en otra escuela profesional."
                ]
            if codigo is not None and codigo != ficha.codigo:
                campos["codigo_estudiante"] = [
                    "El estudiante ya tiene otro código registrado."
                ]
            if campos:
                raise _invalido(campos)
            return None
        if codigo is None:
            raise _invalido({"codigo_estudiante": ["Indique el código de estudiante."]})
        if self.repositorio.codigo_estudiante_en_uso(codigo):
            raise _invalido({"codigo_estudiante": ["Ese código ya está registrado."]})
        self.repositorio.crear_ficha_estudiante(usuario.id, codigo, solicitud.escuela_id)
        return "ESTUDIANTE"

    def _preparar_docente(
        self, usuario: UsuarioAdmin, solicitud: SolicitudAsignacion
    ) -> str | None:
        ficha = usuario.docente
        if ficha is not None:
            if solicitud.facultad_id is not None and solicitud.facultad_id != ficha.facultad_id:
                raise _invalido({
                    "facultad_id": ["El docente ya está registrado en otra facultad."]
                })
            return None
        if solicitud.facultad_id is None:
            raise _invalido({"facultad_id": ["Indique la facultad del docente."]})
        self.repositorio.crear_ficha_docente(usuario.id, solicitud.facultad_id)
        return "DOCENTE"


class RevocarRol(_CasoAdministracion):
    def ejecutar(self, actor: Asignacion, asignacion_id: UUID) -> AsignacionDetalle:
        exigir(actor, Accion.ADMINISTRAR_USUARIOS)

        def operar() -> AsignacionDetalle:
            # El rol de una asignación no cambia. Si es ADMINISTRADOR, se bloquean primero todas
            # las asignaciones ADMINISTRADOR vigentes, siempre en el mismo orden: dos
            # revocaciones simultáneas se esperan en lugar de bloquearse mutuamente.
            previa = self.repositorio.asignacion(asignacion_id)
            if previa is None:
                raise NoEncontrado("La asignación de rol no existe.")
            administradores = (
                self.repositorio.bloquear_administradores_vigentes()
                if previa.rol is Rol.ADMINISTRADOR else []
            )
            asignacion = self.repositorio.bloquear_asignacion(asignacion_id)
            if asignacion is None:  # pragma: no cover - las asignaciones no se borran
                raise NoEncontrado("La asignación de rol no existe.")
            if not asignacion.vigente:
                raise Conflicto(
                    "La asignación ya estaba revocada.", codigo="ASIGNACION_NO_VIGENTE"
                )
            if asignacion.rol is Rol.ADMINISTRADOR:
                otros = {
                    usuario
                    for ident, usuario in administradores
                    if ident != asignacion.id and usuario != asignacion.usuario_id
                }
                if not otros:
                    raise Conflicto(
                        "No se puede revocar la última asignación de administrador vigente.",
                        codigo="ULTIMO_ADMINISTRADOR",
                    )
            revocada = self.repositorio.revocar(asignacion.id)
            self._auditar(
                actor, "ROL_REVOCADO", "AsignacionRol", asignacion.id,
                usuario_asignado=str(asignacion.usuario_id), rol=asignacion.rol.value,
                autorrevocacion=asignacion.usuario_id == actor.usuario_id,
            )
            return revocada

        return self._en_transaccion(operar)
