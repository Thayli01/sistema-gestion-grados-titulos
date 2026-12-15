"""Requisitos de la titulación por tesis (FR-012, FR-016, FR-021; RCU N.° 3403-2024-UNSCH-CU).

Cada requisito transcribe un literal del reglamento: Art. 15 (solicitud de revisión del proyecto),
Art. 24 (presentación de la tesis concluida), Art. 29 (solicitud de sustentación) y Art. 73 a)–n)
(trámite del título profesional). Los documentos se entregan en físico por mesa de partes; la copia
digital no reemplaza esa entrega (FR-006).

Tipos de dato: copia digital (PDF o imagen), número de recibo verificado con el servicio de pagos,
o dato que se consigna. Algunos datos los completa el sistema porque ya los conoce (precarga):
- Art. 15 b), datos del asesor: se registran con la propuesta de asesor al iniciar el trámite.
- Art. 73 a) (URL del repositorio, Disposición Complementaria Novena), g) (grado de bachiller,
  verificado en el servicio simulado; spec US6, escenario 3) e i) (acta de sustentación): spec
  US6, escenario 1.
Requisitos cuya presentación no equivale a cumplimiento validado (`POR_VALIDAR`):
- Art. 73 f): no se precarga. No consta que el acto resolutivo que aprueba la sustentación sea la
  "Resolución de Consejo de Facultad que apruebe la tesis" (spec, aspecto 18).
- Art. 73 l): la copia de la constancia se acepta como documento adjunto; no es originalidad
  verificada (Art. 21; spec, aspecto 19).
No se agregan requisitos ni validaciones de formato que el reglamento no establece.
"""

from dataclasses import dataclass

PDF, IMAGEN, DATO, RECIBO = "ARCHIVO_PDF", "ARCHIVO_IMAGEN", "DATO", "VERIFICACION_EXTERNA"

FOTOGRAFIAS = (
    "Dos fotografías iguales, tamaño pasaporte a color (5 cm de alto x 4 cm de ancho), en fondo "
    "blanco, impresas (a color), actuales: varones con terno y corbata; damas con vestido sastre; "
    "sin lentes, bufanda ni gorro; al reverso, los apellidos y nombres. Las fotografías impresas "
    "se entregan en el expediente físico."
)


@dataclass(frozen=True)
class RequisitoTitulacion:
    codigo: str
    subproceso: str
    descripcion: str
    articulo: str
    tipo_dato: str


def _r(codigo: str, subproceso: str, articulo: str, tipo: str, texto: str) -> RequisitoTitulacion:
    return RequisitoTitulacion(codigo, subproceso, texto, articulo, tipo)


REQUISITOS: tuple[RequisitoTitulacion, ...] = (
    # Art. 15: solicitud dirigida a la facultad, para revisión del proyecto de tesis, adjuntando:
    _r("PROY_SOLICITUD", "PROYECTO", "Art. 15", PDF,
       "Solicitud dirigida a la facultad, para revisión del proyecto de tesis."),
    _r("PROY_DOCUMENTO", "PROYECTO", "Art. 15 a)", PDF,
       "01 ejemplar del proyecto de tesis en físico y en digital."),
    _r("PROY_DATOS_ASESOR", "PROYECTO", "Art. 15 b)", DATO,
       "Datos del asesor/a del proyecto de tesis, designado por el tesista o tesistas; en lo "
       "posible del área correspondiente. Puede ser docente nombrado o contratado con dos años a "
       "más de antigüedad."),
    _r("PROY_RECIBO_PAGO", "PROYECTO", "Art. 15 c)", RECIBO,
       "Recibo de pago por derecho de presentación de proyecto de tesis, según TUPA."),
    # Art. 24: concluida la tesis, el/la tesista presenta a la facultad:
    _r("TES_SOLICITUD", "EJECUCION", "Art. 24 a)", PDF,
       "Solicitud para revisión y aprobación por el jurado revisor."),
    _r("TES_DOCUMENTO", "EJECUCION", "Art. 24 b)", PDF,
       "03 ejemplares de la tesis en físico y en digital."),
    _r("TES_RECIBO_PAGO", "EJECUCION", "Art. 24 c)", RECIBO, "Recibo de pago, según TUPA."),
    # Art. 29: el/la tesista o tesistas, para la sustentación, presenta:
    _r("SUS_SOLICITUD", "SUSTENTACION", "Art. 29 a)", PDF,
       "Solicitud al decano/a de su facultad para la determinación de fecha y hora de la "
       "sustentación de la tesis."),
    _r("SUS_RECIBO_PAGO", "SUSTENTACION", "Art. 29 b)", RECIBO,
       "Recibo por derecho de sustentación."),
    _r("SUS_EJEMPLARES", "SUSTENTACION", "Art. 29 c)", PDF,
       "Ejemplares de la tesis en físico (03) y digital. En físico, impreso en ambas caras de la "
       "hoja."),
    _r("SUS_DICTAMEN_JURADO", "SUSTENTACION", "Art. 29 d)", PDF,
       "El dictamen favorable del jurado revisor, con el registro de las firmas de todos los "
       "miembros."),
    # Art. 73: expediente en físico, mediante mesa de partes, con los requisitos administrativos:
    _r("TIT_SOLICITUD", "TRAMITE_TITULO", "Art. 73 a)", PDF,
       "Solicitud dirigida al decano de la facultad de procedencia, con especificación de la "
       "modalidad, precisando el URL de la tesis del repositorio institucional."),
    _r("TIT_URL_REPOSITORIO", "TRAMITE_TITULO", "Art. 73 a); Disposición Novena", DATO,
       "URL de la tesis en el repositorio institucional."),
    _r("TIT_RECIBO_PAGO", "TRAMITE_TITULO", "Art. 73 b)", RECIBO,
       "Recibo de pago por derecho de título profesional."),
    _r("TIT_COPIA_GRADO_BACHILLER", "TRAMITE_TITULO", "Art. 73 c)", PDF,
       "Copia simple del grado académico de bachiller."),
    _r("TIT_FOTOGRAFIAS", "TRAMITE_TITULO", "Art. 73 d)", IMAGEN, FOTOGRAFIAS),
    _r("TIT_TESIS_PDF", "TRAMITE_TITULO", "Art. 73 e)", PDF,
       "La tesis (archivos completos), guardada en formato PDF editable en CD indicando el URL. "
       "El CD se entrega en el expediente físico (spec, aspecto 11)."),
    _r("TIT_RESOLUCION_SUSTENTACION", "TRAMITE_TITULO", "Art. 73 f)", DATO,
       "Número y fecha de la Resolución de Consejo de Facultad que aprueba la tesis."),
    _r("TIT_GRADO_BACHILLER", "TRAMITE_TITULO", "Art. 73 g)", DATO,
       "Constancia de inscripción del grado académico de bachiller en SUNEDU (verificada en el "
       "servicio simulado)."),
    _r("TIT_COPIA_DNI", "TRAMITE_TITULO", "Art. 73 h)", PDF, "Copia simple de DNI."),
    _r("TIT_ACTA_SUSTENTACION", "TRAMITE_TITULO", "Art. 73 i)", DATO,
       "Copia simple del acta de sustentación de tesis."),
    _r("TIT_ANIO_CULMINACION", "TRAMITE_TITULO", "Art. 73 j)", DATO,
       "Consignar fecha del año de culminación de estudios."),
    _r("TIT_FECHA_PRIMERA_MATRICULA", "TRAMITE_TITULO", "Art. 73 k)", DATO,
       "Consignar fecha de la primera matrícula."),
    _r("TIT_CONSTANCIA_ORIGINALIDAD", "TRAMITE_TITULO", "Art. 73 l)", PDF,
       "Constancia de originalidad de la tesis."),
    _r("TIT_DJ_ANTECEDENTES", "TRAMITE_TITULO", "Art. 73 m)", PDF,
       "Declaración jurada simple de no tener antecedentes judiciales ni penales."),
    _r("TIT_DJ_NO_ADEUDO", "TRAMITE_TITULO", "Art. 73 n)", PDF,
       "Declaración jurada simple de no adeudar a la Facultad, Dirección de Bienestar "
       "Universitario, Unidad de Biblioteca."),
)

PRECARGADOS = (
    "TIT_GRADO_BACHILLER",
    "TIT_ACTA_SUSTENTACION",
    "TIT_URL_REPOSITORIO",
)

POR_VALIDAR = {
    "TIT_RESOLUCION_SUSTENTACION": (
        "Pendiente de validación: lo consigna el titulando. No consta que el acto que aprueba la "
        "sustentación sea la Resolución de Consejo de Facultad que aprueba la tesis (spec, "
        "aspecto 18)."
    ),
    "TIT_CONSTANCIA_ORIGINALIDAD": (
        "Documento adjunto pendiente de validación de originalidad: la copia presentada no "
        "constituye originalidad verificada (Art. 21; spec, aspecto 19)."
    ),
}

# Recibos verificados con el servicio de pagos: concepto de cobro de cada uno.
CONCEPTO_RECIBO = {
    "PROY_RECIBO_PAGO": "PROYECTO_TESIS",
    "TES_RECIBO_PAGO": "REVISION_TESIS",
    "SUS_RECIBO_PAGO": "SUSTENTACION",
    "TIT_RECIBO_PAGO": "TITULO_PROFESIONAL",
}
