"""Puertos de las integraciones externas (T066; research R12). El dominio depende solo de estas
interfaces; los adaptadores HTTP están en `integraciones/infraestructura/`."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class SituacionAcademica:
    codigo: str
    dni: str
    escuela_codigo: str
    estudios_aprobados: bool
    creditos_aprobados: int
    creditos_requeridos: int
    curso_trabajo_investigacion_aprobado: bool
    anio_primera_matricula: int | None
    anio_culminacion: int | None
    bachiller_obtenido: bool
    idioma_acreditado: bool
    idioma_fuente: str
    idioma: str


@dataclass(frozen=True)
class VerificacionRecibo:
    numero: str
    valido: bool
    concepto: str
    monto: float
    fecha_pago: date | None
    motivo_rechazo: str | None


class RegistroAcademico(Protocol):
    def situacion(self, codigo: str) -> SituacionAcademica | None:
        """`None` si el estudiante no existe. Lanza `ServicioExternoNoDisponible`."""
        ...


class Pagos(Protocol):
    def verificar_recibo(self, numero: str, concepto: str, dni: str) -> VerificacionRecibo:
        """Lanza `ServicioExternoNoDisponible`."""
        ...


@dataclass(frozen=True)
class SituacionDocente:
    dni: str
    condicion: str  # NOMBRADO | CONTRATADO
    categoria: str  # PRINCIPAL | ASOCIADO | AUXILIAR
    antiguedad_anios: int
    activo: bool


@dataclass(frozen=True)
class AnalisisOriginalidad:
    analisis_id: str
    porcentaje_similitud: float
    constancia_url: str


class Originalidad(Protocol):
    def analizar(self, contenido: bytes, nombre: str, tipo_trabajo: str) -> AnalisisOriginalidad:
        """`tipo_trabajo`: PROYECTO_TESIS o TESIS. Lanza `ServicioExternoNoDisponible`."""
        ...


class PersonalDocente(Protocol):
    def situacion(self, dni: str) -> SituacionDocente | None:
        """`None` si el docente no existe. Lanza `ServicioExternoNoDisponible`."""
        ...
