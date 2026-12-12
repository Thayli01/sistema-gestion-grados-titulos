"""Modelos del ORM de identidad y acceso (data-model §1; T032).

`Usuario` es el modelo de usuario de Django (`AUTH_USER_MODEL`). Los roles y su ámbito están en
`AsignacionRol`; los permisos se evalúan con el mapa de research R4, no con los permisos de
`django.contrib.auth`, por eso el modelo no usa `PermissionsMixin`.
"""

import uuid
from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad

validar_dni = RegexValidator(r"^[0-9]{8}$", "El DNI debe tener exactamente 8 dígitos.")


class UsuarioManager(BaseUserManager["Usuario"]):
    use_in_migrations = True

    def create_user(
        self, dni: str, correo: str, password: str | None = None, **campos: Any
    ) -> "Usuario":
        if not dni:
            raise ValueError("El DNI es obligatorio.")
        if not correo:
            raise ValueError("El correo es obligatorio.")
        usuario = self.model(dni=dni, correo=self.normalize_email(correo).lower(), **campos)
        usuario.set_password(password)  # sin clave: queda inutilizable para iniciar sesión
        usuario.full_clean(exclude=["password"])
        usuario.save(using=self._db)
        return usuario


class Usuario(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dni = models.CharField(max_length=8, unique=True, validators=[validar_dni])
    nombres = models.CharField(max_length=120)
    apellido_paterno = models.CharField(max_length=120)
    apellido_materno = models.CharField(max_length=120)
    correo = models.EmailField(max_length=254)
    # Un usuario inactivo no puede iniciar sesión (data-model §1).
    activo = models.BooleanField(default=True)

    objects = UsuarioManager()

    USERNAME_FIELD = "dni"
    EMAIL_FIELD = "correo"
    REQUIRED_FIELDS = ["correo", "nombres", "apellido_paterno", "apellido_materno"]

    class Meta:
        db_table = "identidad_usuario"
        constraints = [
            models.CheckConstraint(
                condition=Q(dni__regex=r"^[0-9]{8}$"), name="usuario_dni_8_digitos"
            ),
            # Correo único sin distinguir mayúsculas.
            models.UniqueConstraint(Lower("correo"), name="usuario_correo_unico"),
        ]

    # Django (autenticación y sesiones) consulta `is_active`.
    @property
    def is_active(self) -> bool:  # type: ignore[override]
        return self.activo

    def get_full_name(self) -> str:
        return f"{self.nombres} {self.apellido_paterno} {self.apellido_materno}"

    def get_short_name(self) -> str:
        return self.nombres

    def __str__(self) -> str:
        return f"{self.dni} {self.get_full_name()}"


class Rol(models.TextChoices):
    ESTUDIANTE = "ESTUDIANTE", "Estudiante"
    DIRECTOR_ESCUELA = "DIRECTOR_ESCUELA", "Director de escuela"
    COMISION_DICTAMINADORA = "COMISION_DICTAMINADORA", "Comisión dictaminadora"
    DECANO = "DECANO", "Decano"
    ASESOR = "ASESOR", "Asesor"
    JURADO = "JURADO", "Jurado"
    MESA_PARTES = "MESA_PARTES", "Mesa de Partes"
    PERSONAL_ADMINISTRATIVO = "PERSONAL_ADMINISTRATIVO", "Personal administrativo"
    UNIDAD_CGT = "UNIDAD_CGT", "Unidad de Certificación, Grados y Títulos"
    ADMINISTRADOR = "ADMINISTRADOR", "Administrador"


ROLES_CON_FACULTAD = (
    Rol.DECANO,
    Rol.MESA_PARTES,
    Rol.PERSONAL_ADMINISTRATIVO,
    Rol.COMISION_DICTAMINADORA,
)
ROLES_CON_ESCUELA = (Rol.DIRECTOR_ESCUELA, Rol.ESTUDIANTE)


class AsignacionRol(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name="asignaciones")
    rol = models.CharField(max_length=30, choices=Rol.choices)
    facultad = models.ForeignKey(Facultad, on_delete=models.PROTECT, null=True, blank=True)
    escuela = models.ForeignKey(
        EscuelaProfesional, on_delete=models.PROTECT, null=True, blank=True
    )
    vigente = models.BooleanField(default=True)

    class Meta:
        db_table = "identidad_asignacion_rol"
        constraints = [
            models.CheckConstraint(
                condition=Q(rol__in=Rol.values), name="asignacion_rol_valido"
            ),
            models.CheckConstraint(
                condition=~Q(rol__in=ROLES_CON_FACULTAD) | Q(facultad__isnull=False),
                name="asignacion_rol_facultad_obligatoria",
            ),
            models.CheckConstraint(
                condition=~Q(rol__in=ROLES_CON_ESCUELA) | Q(escuela__isnull=False),
                name="asignacion_rol_escuela_obligatoria",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.usuario_id} {self.rol}"


class Estudiante(models.Model):
    usuario = models.OneToOneField(
        Usuario, on_delete=models.PROTECT, primary_key=True, related_name="estudiante"
    )
    codigo = models.CharField(max_length=20, unique=True)
    escuela = models.ForeignKey(EscuelaProfesional, on_delete=models.PROTECT)
    # Provienen del registro académico simulado (research R12).
    anio_primera_matricula = models.PositiveIntegerField(null=True, blank=True)
    anio_culminacion = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "identidad_estudiante"

    def __str__(self) -> str:
        return self.codigo


class Docente(models.Model):
    """Solo la cuenta y su ámbito. Condición, categoría y antigüedad no se guardan aquí: las
    da el servicio de personal docente (research R12)."""

    usuario = models.OneToOneField(
        Usuario, on_delete=models.PROTECT, primary_key=True, related_name="docente"
    )
    facultad = models.ForeignKey(Facultad, on_delete=models.PROTECT)

    class Meta:
        db_table = "identidad_docente"

    def __str__(self) -> str:
        return str(self.usuario_id)
