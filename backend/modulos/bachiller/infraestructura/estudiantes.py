"""Adaptador `EstudiantesBachiller` (T068)."""

from uuid import UUID

from modulos.expedientes.infraestructura.modelos import Expediente
from modulos.identidad.infraestructura.modelos import Estudiante
from modulos.integraciones.aplicacion.puertos import SituacionAcademica

from ..aplicacion.casos_uso import FichaEstudiante
from ..dominio.procedimiento import PROCEDIMIENTO


class EstudiantesBachillerOrm:
    def ficha_bloqueada(self, usuario_id: UUID) -> FichaEstudiante | None:
        fila = (
            Estudiante.objects.select_for_update(of=("self",))
            .select_related("usuario", "escuela")
            .filter(usuario_id=usuario_id)
            .first()
        )
        if fila is None:
            return None
        return FichaEstudiante(
            usuario_id=fila.usuario_id,
            codigo=fila.codigo,
            dni=fila.usuario.dni,
            escuela_id=fila.escuela_id,
            escuela_codigo=fila.escuela.codigo,
        )

    def solicitud_en_curso(self, usuario_id: UUID) -> bool:
        return Expediente.objects.filter(
            procedimiento=PROCEDIMIENTO,
            integrantes__estudiante_id=usuario_id,
            cerrado_en__isnull=True,
        ).exists()

    def actualizar_datos_academicos(self, usuario_id: UUID, situacion: SituacionAcademica) -> None:
        Estudiante.objects.filter(usuario_id=usuario_id).update(
            anio_primera_matricula=situacion.anio_primera_matricula,
            anio_culminacion=situacion.anio_culminacion,
        )
