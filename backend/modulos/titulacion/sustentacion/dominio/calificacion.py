"""Calificación de la sustentación (FR-018, FR-019; Art. 35, 38, 41–45).

- Nota final (Art. 42): promedio de las notas del jurado redondeado al entero mayor desde 0,5.
- Resultado (Art. 43): 0–10 desaprobado; 11–16 aprobado; 17–19 aprobado con mención honrosa;
  20 aprobado con excelencia.
- Estado del subproceso: aprobado con observaciones (Art. 44) abre el plazo de subsanación; un
  segundo desaprobado exige un nuevo proyecto (Art. 45).
- Oportunidad (Art. 39–41): el jurado delibera y califica en privado después del acto público, así
  que no se registran ni se cierran calificaciones antes de la fecha y hora programadas. El sistema
  no registra el fin del acto público: alcanzar la hora programada es la condición mínima, no la
  prueba de que el acto terminó.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from modulos.compartido.dominio.errores import Conflicto, ReglaNegocioViolada

LIMA = ZoneInfo("America/Lima")

NOTA_MINIMA, NOTA_MAXIMA = 0, 20
INTENTOS_MAXIMOS = 2  # Art. 45
HORAS_PUBLICACION = 48  # Art. 35
HORAS_REPROGRAMACION = 48  # Art. 37


def validar_nota(nota: int) -> None:
    if not NOTA_MINIMA <= nota <= NOTA_MAXIMA:
        raise ReglaNegocioViolada(
            "La nota es un entero de 0 a 20.",
            codigo="DATOS_INVALIDOS",
            campos={"nota": ["Entero de 0 a 20."]},
        )


def calificacion_habilitada(fecha_hora: datetime, ahora: datetime) -> bool:
    """Llegó la fecha y hora programadas de la sustentación (Art. 39–41)."""
    return ahora >= fecha_hora


def exigir_sustentacion_realizada(fecha_hora: datetime, ahora: datetime) -> None:
    if not calificacion_habilitada(fecha_hora, ahora):
        programada = fecha_hora.astimezone(LIMA)
        raise Conflicto(
            "La calificación se registra después del acto de sustentación (Art. 39–41). "
            f"La sustentación está programada para el {programada:%d/%m/%Y} a las "
            f"{programada:%H:%M} (hora de Lima).",
            codigo="SUSTENTACION_NO_REALIZADA",
        )


def nota_final(notas: Sequence[int]) -> int:
    if not notas:
        raise ValueError("Sin notas")
    promedio = Decimal(sum(notas)) / Decimal(len(notas))
    return int(promedio.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def resultado(nota: int) -> str:
    if nota <= 10:
        return "DESAPROBADO"
    if nota <= 16:
        return "APROBADO"
    if nota <= 19:
        return "APROBADO_MENCION_HONROSA"
    return "APROBADO_EXCELENCIA"


def estado_tras_calificar(resultado_final: str, con_observaciones: bool, intento: int) -> str:
    if resultado_final == "DESAPROBADO":
        return "REQUIERE_NUEVO_PROYECTO" if intento >= INTENTOS_MAXIMOS else "DESAPROBADO"
    return "APROBADO_CON_OBSERVACIONES" if con_observaciones else "APROBADO"


def advertencias_programacion(
    fecha_hora: datetime, ahora: datetime, ejemplares_desde: datetime | None
) -> list[str]:
    """Advertencias, no bloqueos: el Decanato decide (Art. 35, 38)."""
    avisos = []
    if fecha_hora - ahora < timedelta(hours=HORAS_PUBLICACION):
        avisos.append(
            "La sustentación es en menos de 48 horas: no alcanza la publicación previa del Art. 35."
        )
    if ejemplares_desde is not None and fecha_hora < ejemplares_desde:
        avisos.append(
            "El jurado no tendría los ejemplares con 7 días hábiles de anticipación (Art. 38)."
        )
    return avisos
