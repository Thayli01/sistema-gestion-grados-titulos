"""Adaptadores de la administración de usuarios y roles (T081; data-model §1).

- `RepositorioAdministracionOrm`: lectura paginada con dos consultas fijas por página, y
  bloqueos `SELECT ... FOR UPDATE` para asignar y revocar.
- `ValidadorClaveDjango`: los validadores de `AUTH_PASSWORD_VALIDATORS`.
- `CatalogoAmbitoOrm`: facultades y escuelas activas.
- `UnidadTrabajoDjango`: transacción atómica.
"""

from contextlib import AbstractContextManager
from uuid import UUID

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q, QuerySet

from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.compartido.dominio.errores import ReglaNegocioViolada
from modulos.identidad.aplicacion.administracion import (
    AsignacionDetalle,
    DatosUsuarioNuevo,
    PerfilDocente,
    PerfilEstudiante,
    UsuarioAdmin,
)
from modulos.identidad.dominio.permisos import Rol

from .modelos import AsignacionRol, Docente, Estudiante, Usuario

DNI_DUPLICADO = "Ya existe un usuario con este DNI."
CORREO_DUPLICADO = "Ya existe un usuario con este correo."


class UnidadTrabajoDjango:
    def transaccion(self) -> AbstractContextManager[None]:
        return transaction.atomic()


class ValidadorClaveDjango:
    def errores(self, clave: str, datos: DatosUsuarioNuevo) -> list[str]:
        # Usuario sin guardar: los validadores comparan la clave con el DNI, nombres y correo.
        usuario = Usuario(
            dni=datos.dni, nombres=datos.nombres, apellido_paterno=datos.apellido_paterno,
            apellido_materno=datos.apellido_materno, correo=datos.correo,
        )
        try:
            validate_password(clave, usuario)
        except ValidationError as error:
            return [str(m) for m in error.messages]
        return []


class CatalogoAmbitoOrm:
    def facultad_activa(self, facultad_id: int) -> bool:
        return Facultad.objects.filter(pk=facultad_id, activa=True).exists()

    def facultad_de_escuela_activa(self, escuela_id: int) -> int | None:
        fila = (
            EscuelaProfesional.objects.filter(pk=escuela_id, activa=True)
            .values_list("facultad_id", flat=True)
            .first()
        )
        return int(fila) if fila is not None else None


def _asignacion(fila: AsignacionRol) -> AsignacionDetalle:
    return AsignacionDetalle(
        id=fila.pk,
        usuario_id=fila.usuario_id,
        rol=Rol(fila.rol),
        facultad_id=fila.facultad_id,
        facultad_nombre=fila.facultad.nombre if fila.facultad_id else None,
        escuela_id=fila.escuela_id,
        escuela_nombre=fila.escuela.nombre if fila.escuela_id else None,
        vigente=fila.vigente,
    )


def _usuario(fila: Usuario) -> UsuarioAdmin:
    estudiante = getattr(fila, "estudiante", None)
    docente = getattr(fila, "docente", None)
    return UsuarioAdmin(
        id=fila.pk,
        dni=fila.dni,
        nombres=fila.nombres,
        apellido_paterno=fila.apellido_paterno,
        apellido_materno=fila.apellido_materno,
        correo=fila.correo,
        activo=fila.activo,
        # Vigentes primero; luego por rol.
        asignaciones=[_asignacion(a) for a in fila.asignaciones.all()],
        estudiante=PerfilEstudiante(
            codigo=estudiante.codigo,
            escuela_id=estudiante.escuela_id,
            escuela_nombre=estudiante.escuela.nombre,
        ) if estudiante else None,
        docente=PerfilDocente(
            facultad_id=docente.facultad_id, facultad_nombre=docente.facultad.nombre
        ) if docente else None,
    )


class RepositorioAdministracionOrm:
    def _consulta(self) -> QuerySet[Usuario]:
        return Usuario.objects.select_related(
            "estudiante__escuela", "docente__facultad"
        ).prefetch_related(
            Prefetch(
                "asignaciones",
                queryset=AsignacionRol.objects.select_related("facultad", "escuela").order_by(
                    "-vigente", "rol", "id"
                ),
            )
        )

    def listar(self, buscar: str, pagina: int, por_pagina: int) -> tuple[int, list[UsuarioAdmin]]:
        consulta = Usuario.objects.all()
        for termino in buscar.split():
            consulta = consulta.filter(
                Q(dni__startswith=termino) | Q(correo__icontains=termino)
                | Q(nombres__icontains=termino) | Q(apellido_paterno__icontains=termino)
                | Q(apellido_materno__icontains=termino)
            )
        total = consulta.count()
        inicio = (pagina - 1) * por_pagina
        ids = list(
            consulta.order_by("apellido_paterno", "apellido_materno", "nombres", "id")
            .values_list("id", flat=True)[inicio:inicio + por_pagina]
        )
        filas = {u.pk: u for u in self._consulta().filter(pk__in=ids)}
        return total, [_usuario(filas[i]) for i in ids]

    def obtener(self, usuario_id: UUID) -> UsuarioAdmin | None:
        fila = self._consulta().filter(pk=usuario_id).first()
        return _usuario(fila) if fila else None

    def campos_duplicados(self, dni: str, correo: str) -> dict[str, list[str]]:
        campos: dict[str, list[str]] = {}
        if Usuario.objects.filter(dni=dni).exists():
            campos["dni"] = [DNI_DUPLICADO]
        if Usuario.objects.filter(correo__iexact=correo).exists():
            campos["correo"] = [CORREO_DUPLICADO]
        return campos

    def crear_usuario(self, datos: DatosUsuarioNuevo) -> UUID:
        try:
            with transaction.atomic():
                usuario = Usuario.objects.create_user(
                    dni=datos.dni, password=datos.clave, correo=datos.correo,
                    nombres=datos.nombres, apellido_paterno=datos.apellido_paterno,
                    apellido_materno=datos.apellido_materno,
                )
        except IntegrityError as error:
            # Otro administrador registró el mismo DNI o correo al mismo tiempo.
            raise ReglaNegocioViolada(
                "Revise los datos indicados.", codigo="DATOS_INVALIDOS",
                campos=self.campos_duplicados(datos.dni, datos.correo)
                or {"dni": [DNI_DUPLICADO]},
            ) from error
        return UUID(str(usuario.pk))

    def bloquear_usuario(self, usuario_id: UUID) -> UsuarioAdmin | None:
        if not Usuario.objects.select_for_update().filter(pk=usuario_id).exists():
            return None
        return self.obtener(usuario_id)

    def existe_asignacion_vigente(
        self, usuario_id: UUID, rol: Rol, facultad_id: int | None, escuela_id: int | None
    ) -> bool:
        return AsignacionRol.objects.filter(
            usuario_id=usuario_id, rol=rol.value, facultad_id=facultad_id,
            escuela_id=escuela_id, vigente=True,
        ).exists()

    def codigo_estudiante_en_uso(self, codigo: str) -> bool:
        return Estudiante.objects.filter(codigo__iexact=codigo).exists()

    def crear_ficha_estudiante(self, usuario_id: UUID, codigo: str, escuela_id: int) -> None:
        try:
            with transaction.atomic():
                Estudiante.objects.create(usuario_id=usuario_id, codigo=codigo,
                                          escuela_id=escuela_id)
        except IntegrityError as error:
            raise ReglaNegocioViolada(
                "Revise los datos indicados.", codigo="DATOS_INVALIDOS",
                campos={"codigo_estudiante": ["Ese código ya está registrado."]},
            ) from error

    def crear_ficha_docente(self, usuario_id: UUID, facultad_id: int) -> None:
        Docente.objects.create(usuario_id=usuario_id, facultad_id=facultad_id)

    def crear_asignacion(
        self, usuario_id: UUID, rol: Rol, facultad_id: int | None, escuela_id: int | None
    ) -> AsignacionDetalle:
        fila = AsignacionRol.objects.create(
            usuario_id=usuario_id, rol=rol.value, facultad_id=facultad_id,
            escuela_id=escuela_id,
        )
        return self._detalle(fila.pk)

    def _detalle(self, asignacion_id: UUID) -> AsignacionDetalle:
        return _asignacion(
            AsignacionRol.objects.select_related("facultad", "escuela").get(pk=asignacion_id)
        )

    def asignacion(self, asignacion_id: UUID) -> AsignacionDetalle | None:
        if not AsignacionRol.objects.filter(pk=asignacion_id).exists():
            return None
        return self._detalle(asignacion_id)

    def bloquear_asignacion(self, asignacion_id: UUID) -> AsignacionDetalle | None:
        if not AsignacionRol.objects.select_for_update().filter(pk=asignacion_id).exists():
            return None
        return self._detalle(asignacion_id)

    def bloquear_administradores_vigentes(self) -> list[tuple[UUID, UUID]]:
        return [
            (fila.pk, fila.usuario_id)
            for fila in AsignacionRol.objects.select_for_update(of=("self",))
            .filter(rol=Rol.ADMINISTRADOR.value, vigente=True, usuario__activo=True)
            .order_by("id")
            .only("id", "usuario_id")
        ]

    def revocar(self, asignacion_id: UUID) -> AsignacionDetalle:
        AsignacionRol.objects.filter(pk=asignacion_id).update(vigente=False)
        return self._detalle(asignacion_id)
