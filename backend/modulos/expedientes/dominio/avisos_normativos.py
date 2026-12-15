"""Catálogo de avisos normativos (T047; spec, "Aspectos de la normativa pendientes de
validación"; Constitución, Principio VIII). Python puro.

Cada aviso registra un aspecto pendiente de los 19 de spec.md: código, texto y artículos. El
detalle del expediente muestra los que aplican a su procedimiento. Este módulo **no contiene
ninguna regla que los resuelva**: solo informa.
"""

from dataclasses import dataclass

BACHILLER = "BACHILLER"
TITULACION_TESIS = "TITULACION_TESIS"
AMBOS = frozenset({BACHILLER, TITULACION_TESIS})
TITULACION = frozenset({TITULACION_TESIS})


@dataclass(frozen=True)
class AvisoNormativo:
    codigo: str
    titulo: str
    texto: str
    articulos: tuple[str, ...]
    procedimientos: frozenset[str]

    @property
    def descripcion(self) -> str:
        return f"Pendiente de validación normativa ({self.titulo}): {self.texto}"


AVISOS: tuple[AvisoNormativo, ...] = (
    AvisoNormativo(
        "ASPECTO_01", "nombre de la unidad",
        "el Art. 12 dice \"Unidad de Certificación, Grados y Títulos\" y el Art. 75, \"Oficina "
        "de Certificación, Grados y Títulos\".",
        ("Art. 12", "Art. 75"), AMBOS,
    ),
    AvisoNormativo(
        "ASPECTO_02", "destinatario del proyecto de tesis",
        "el Art. 15 dirige la solicitud \"a la facultad\" sin precisar quién la recibe; el Art. 16 "
        "asigna la nominación del jurado al Decano y al Director.",
        ("Art. 15", "Art. 16"), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_03", "plazo del jurado revisor del proyecto",
        "el Art. 18 fija 15 días hábiles para el dictamen sin decir desde cuándo se cuentan; no se "
        "calcula ese vencimiento ni se generan alertas para él.",
        ("Art. 18",), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_04", "después de la segunda ronda de observaciones",
        "los Art. 18 y 26 limitan las observaciones a 02 ocasiones, pero no dicen qué pasa si "
        "después de la segunda subsisten.",
        ("Art. 18", "Art. 26"), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_05", "incumplimiento de plazos de los tesistas",
        "los Art. 19 (07 días hábiles) y 44 (15 días hábiles) no fijan consecuencias si no se "
        "cumplen.",
        ("Art. 19", "Art. 44"), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_06", "sustentación fuera de plazo",
        "el Art. 28 exige sustentar en 30 días hábiles desde la aprobación, sin consecuencia "
        "definida.",
        ("Art. 28",), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_07", "inicio del trámite de título",
        "el Art. 46 da 30 días hábiles para continuar el trámite y anula lo actuado a los 06 "
        "meses; no está claro qué ocurre entre ambos plazos.",
        ("Art. 46", "Art. 71"), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_08", "unidad de las 48 horas",
        "los Art. 35 y 37 hablan de 48 horas, sin indicar si son horas corridas o hábiles.",
        ("Art. 35", "Art. 37"), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_09", "plazo de la Unidad de Certificación, Grados y Títulos",
        "el Art. 75 remite a \"su propio reglamento\", que no está disponible.",
        ("Art. 75",), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_10", "modalidad virtual",
        "el Art. 1 se adapta a la modalidad presencial; la Disposición Octava y la Final Tercera "
        "la extienden a la modalidad virtual, y los Art. 40 y 65 difieren sobre el público.",
        ("Art. 1", "Art. 40", "Art. 65", "Disposición Octava", "Disposición Final Tercera"),
        AMBOS,
    ),
    AvisoNormativo(
        "ASPECTO_11", "medio de entrega",
        "el Art. 73 e) exige la tesis en \"PDF editable en CD\"; el CD sigue formando parte del "
        "expediente físico y el sistema solo guarda la copia digital.",
        ("Art. 73 e)",), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_12", "tesis grupal",
        "el Art. 14 permite hasta dos integrantes \"según la determinación de cada facultad\"; no "
        "se sabe qué facultades lo admiten.",
        ("Art. 14",), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_13", "numeración del reglamento",
        "el reglamento tiene dos \"Título III\".",
        ("Título III",), AMBOS,
    ),
    AvisoNormativo(
        "ASPECTO_14", "presentación completamente digital",
        "reemplazar la entrega física por una presentación solo digital requiere autorización "
        "institucional; mientras no exista, rige la modalidad híbrida.",
        ("FR-006",), AMBOS,
    ),
    AvisoNormativo(
        "ASPECTO_15", "segundo desaprobado en la sustentación",
        "el Art. 45 establece la regla académica, pero no el tratamiento administrativo del "
        "expediente; el sistema no cierra ni crea expedientes por sí mismo.",
        ("Art. 45",), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_16", "trámite de título en tesis grupales",
        "el Art. 73 no indica si dos tesistas presentan un expediente físico conjunto o uno cada "
        "uno; se modela provisionalmente un trámite por integrante.",
        ("Art. 73",), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_17", "evento de inicio del plazo de la Escuela Profesional",
        "el Art. 11 fija 05 días hábiles para tramitar el expediente a la Comisión dictaminadora "
        "sin precisar desde qué evento se cuentan; no se calcula ese vencimiento. Los 05 días de "
        "la Comisión sí se cuentan desde que recibe el expediente.",
        ("Art. 11",), frozenset({BACHILLER}),
    ),
    AvisoNormativo(
        "ASPECTO_18", "resolución del Art. 73 f)",
        "no consta que el acto resolutivo que aprueba la sustentación (Art. 48) sea la "
        "\"Resolución de Consejo de Facultad que apruebe la tesis\"; el requisito f) no se "
        "precarga, lo consigna el titulando y queda pendiente de validación.",
        ("Art. 28", "Art. 48", "Art. 73 f)"), TITULACION,
    ),
    AvisoNormativo(
        "ASPECTO_19", "reglamento de originalidad",
        "el Art. 21 remite al Reglamento de originalidad (RCU N.° 039-2021-UNSCH-CU), que no está "
        "disponible; el porcentaje de similitud se registra sin calificarlo y la constancia del "
        "Art. 73 l) queda pendiente de validación.",
        ("Art. 21", "Art. 73 l)"), TITULACION,
    ),
)


# Avisos que no son aspectos normativos de spec.md sino información incompleta en el sistema.
AVISOS_ADICIONALES: tuple[AvisoNormativo, ...] = ()


def avisos_para(procedimiento: str) -> list[AvisoNormativo]:
    return [a for a in (*AVISOS, *AVISOS_ADICIONALES) if procedimiento in a.procedimientos]
