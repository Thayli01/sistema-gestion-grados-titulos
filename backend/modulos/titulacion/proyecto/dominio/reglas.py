"""Reglas del proyecto de tesis (T104; FR-011, FR-013; Art. 14–16, 20, 32).

Se evalúan sobre la verificación que devuelve el servicio de personal docente, nunca sobre datos
maestros locales (research R12).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from modulos.compartido.dominio.errores import ReglaNegocioViolada

MAXIMO_INTEGRANTES = 2  # Art. 14
MIEMBROS_JURADO = 3  # Art. 16
ANTIGUEDAD_MINIMA_CONTRATADO = 2  # Art. 15 b, 32
ORDEN_CATEGORIA = {"PRINCIPAL": 3, "ASOCIADO": 2, "AUXILIAR": 1}


@dataclass(frozen=True)
class DocenteVerificado:
    usuario_id: UUID
    dni: str
    nombre: str
    condicion: str  # NOMBRADO | CONTRATADO
    categoria: str  # PRINCIPAL | ASOCIADO | AUXILIAR
    antiguedad_anios: int
    activo: bool

    def constancia(self) -> dict[str, object]:
        return {
            "dni": self.dni,
            "condicion": self.condicion,
            "categoria": self.categoria,
            "antiguedad_anios": self.antiguedad_anios,
            "activo": self.activo,
        }


def validar_integrantes(cantidad: int, permite_tesis_grupal: bool) -> None:
    if cantidad > MAXIMO_INTEGRANTES:
        raise ReglaNegocioViolada(
            "Un proyecto de tesis tiene como máximo dos integrantes (Art. 14).",
            codigo="MAXIMO_INTEGRANTES",
            campos={"segundo_integrante_codigo": ["Máximo dos integrantes."]},
        )
    if cantidad == MAXIMO_INTEGRANTES and not permite_tesis_grupal:
        raise ReglaNegocioViolada(
            "Su Escuela Profesional no admite tesis de dos integrantes.",
            codigo="TESIS_GRUPAL_NO_PERMITIDA",
            campos={"segundo_integrante_codigo": ["La escuela no admite tesis grupal."]},
        )


def puede_ser_asesor(docente: DocenteVerificado) -> bool:
    """Docente activo nombrado, o contratado con dos años o más (Art. 15 b, 32)."""
    if not docente.activo:
        return False
    if docente.condicion == "NOMBRADO":
        return True
    return (
        docente.condicion == "CONTRATADO"
        and docente.antiguedad_anios >= ANTIGUEDAD_MINIMA_CONTRATADO
    )


def presidente_sugerido(miembros: Sequence[DocenteVerificado]) -> DocenteVerificado | None:
    """El de mayor categoría y, a igual categoría, el de mayor antigüedad (Art. 16)."""
    if not miembros:
        return None
    return max(
        miembros,
        key=lambda d: (ORDEN_CATEGORIA.get(d.categoria, 0), d.antiguedad_anios),
    )


def validar_jurado(
    miembros: Sequence[DocenteVerificado],
    presidente_id: UUID,
    asesor_id: UUID,
    justificacion_contratados: str,
) -> None:
    """Exactamente 3 docentes activos y distintos, entre ellos el asesor y el presidente;
    los contratados solo con justificación (Art. 16, 20; FR-013)."""
    ids = [m.usuario_id for m in miembros]
    if len(ids) != MIEMBROS_JURADO or len(set(ids)) != MIEMBROS_JURADO:
        raise ReglaNegocioViolada(
            "El jurado tiene exactamente tres miembros distintos (Art. 16).",
            codigo="JURADO_INCOMPLETO",
            campos={"miembros": ["Indique tres docentes distintos."]},
        )
    if asesor_id not in ids:
        raise ReglaNegocioViolada(
            "El asesor integra el jurado revisor (Art. 16).",
            codigo="ASESOR_FUERA_DEL_JURADO",
            campos={"miembros": ["Incluya al asesor del proyecto."]},
        )
    if presidente_id not in ids:
        raise ReglaNegocioViolada(
            "El presidente debe ser uno de los miembros.",
            codigo="DATOS_INVALIDOS",
            campos={"presidente_id": ["Elija un miembro del jurado."]},
        )
    inactivos = [m.nombre for m in miembros if not m.activo]
    if inactivos:
        raise ReglaNegocioViolada(
            "Hay docentes que no figuran como activos en el servicio de personal docente: "
            + ", ".join(inactivos)
            + ".",
            codigo="DOCENTE_NO_VIGENTE",
            campos={"miembros": ["Docente no activo."]},
        )
    if any(m.condicion == "CONTRATADO" for m in miembros) and not justificacion_contratados.strip():
        raise ReglaNegocioViolada(
            "Un docente contratado integra el jurado solo con justificación (Art. 20).",
            codigo="JUSTIFICACION_CONTRATADOS_REQUERIDA",
            campos={"justificacion_contratados": ["Obligatoria si hay docentes contratados."]},
        )
