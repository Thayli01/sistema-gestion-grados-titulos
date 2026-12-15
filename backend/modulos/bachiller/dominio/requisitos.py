"""Requisitos del grado de bachiller (T067; FR-009; Art. 9–10 del RCU N.° 3403-2024-UNSCH-CU).

Art. 10: el interesado presenta **en físico, por mesa de partes**, el expediente dirigido al
Director de la Escuela Profesional con los requisitos a)–i). La copia digital de cada uno no
reemplaza esa presentación (FR-006): el expediente solo avanza con la recepción física.

Art. 9 y literal i): el conocimiento de idiomas se acredita con certificación del INDI o con el
acta de evaluación final de las escuelas que desarrollan esas asignaturas; **cada programa de
estudios determina el o los idiomas en su propio reglamento**. La certificación del INDI del
literal i) se exige solo a las escuelas profesionales que **no cursaron** esas asignaturas en su
plan de estudios. Por eso i) no es un requisito general: se configura como ajuste del catálogo por
escuela (`TipoRequisito.escuela`, Art. 1) solo para esos programas, con los idiomas que fije su
reglamento.

Los tipos de dato reflejan lo que pide cada literal: copia digital del documento, el número del
recibo (verificado con el servicio de pagos) o un dato que se consigna (c, d). No se agregan
validaciones de formato que el reglamento no exige.

Python puro: lo usan los datos de demostración y las pruebas para cargar el catálogo, que sigue
siendo la fuente en tiempo de ejecución (administrable).
"""

from dataclasses import dataclass

ARCHIVO_PDF = "ARCHIVO_PDF"
ARCHIVO_IMAGEN = "ARCHIVO_IMAGEN"
DATO = "DATO"
VERIFICACION_EXTERNA = "VERIFICACION_EXTERNA"

CODIGO_IDIOMA = "BAC_IDIOMA_INDI"


@dataclass(frozen=True)
class RequisitoBachiller:
    codigo: str
    literal: str
    descripcion: str
    tipo_dato: str

    @property
    def articulo(self) -> str:
        return f"Art. 10 {self.literal}"


GENERALES: tuple[RequisitoBachiller, ...] = (
    RequisitoBachiller(
        "BAC_SOLICITUD",
        "a)",
        "Solicitud dirigida al Director de la Escuela Profesional de la facultad de procedencia.",
        ARCHIVO_PDF,
    ),
    RequisitoBachiller(
        "BAC_RECIBO_PAGO",
        "b)",
        "Recibo de pago por derecho de grado académico de bachiller.",
        VERIFICACION_EXTERNA,
    ),
    RequisitoBachiller(
        "BAC_ANIO_CULMINACION",
        "c)",
        "Consignar datos del año de culminación de estudios.",
        DATO,
    ),
    RequisitoBachiller(
        "BAC_FECHA_PRIMERA_MATRICULA",
        "d)",
        "Consignar la fecha de la primera matrícula.",
        DATO,
    ),
    RequisitoBachiller(
        "BAC_CERTIFICADO_ESTUDIOS",
        "e)",
        "Copia simple del certificado de estudios.",
        ARCHIVO_PDF,
    ),
    RequisitoBachiller(
        "BAC_DJ_ANTECEDENTES",
        "f)",
        "Declaración jurada simple de no tener antecedentes judiciales ni penales.",
        ARCHIVO_PDF,
    ),
    RequisitoBachiller(
        "BAC_FOTOGRAFIAS",
        "g)",
        "Dos fotografías iguales actuales, tamaño pasaporte a color (5 cm de alto x 4 cm de "
        "ancho), en fondo blanco, impresas (a colores): varones con terno y corbata; damas con "
        "vestido sastre; sin lentes, bufanda ni gorro; al reverso, los apellidos y nombres. Las "
        "fotografías impresas se entregan en el expediente físico.",
        ARCHIVO_IMAGEN,
    ),
    RequisitoBachiller(
        "BAC_DJ_NO_ADEUDO",
        "h)",
        "Declaración jurada simple de no adeudar a la Facultad, Dirección de Bienestar "
        "Universitario y Unidad de Biblioteca.",
        ARCHIVO_PDF,
    ),
)


def requisito_idioma(idiomas: str) -> RequisitoBachiller:
    """Literal i), para un programa que no cursó las asignaturas de idioma del Art. 9.
    `idiomas` es lo que fija el reglamento del programa (p. ej. "inglés")."""
    return RequisitoBachiller(
        CODIGO_IDIOMA,
        "i)",
        "Certificación simple de conocimiento de idiomas expedida por el INDI "
        f"({idiomas}, según el reglamento del programa de estudios; Art. 9).",
        ARCHIVO_PDF,
    )


def requisitos_de_programa(
    idioma_en_plan_de_estudios: bool, idiomas: str = ""
) -> tuple[RequisitoBachiller, ...]:
    """Requisitos del Art. 10 que aplican a un programa: a)–h) siempre; i) solo si el plan de
    estudios no incluyó las asignaturas de idioma (Art. 9; Art. 10 i)."""
    if idioma_en_plan_de_estudios:
        return GENERALES
    if not idiomas.strip():
        raise ValueError("Indique el o los idiomas que fija el reglamento del programa (Art. 9).")
    return (*GENERALES, requisito_idioma(idiomas.strip()))
