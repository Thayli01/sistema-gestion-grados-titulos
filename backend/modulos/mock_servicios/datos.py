"""Datos ficticios de los servicios simulados (T065; Principio X; research R12).

Todo es inventado y coincide con las cuentas de `cargar_demo` (DNI 9000…, códigos DEMO-…). No
representa a ninguna persona ni a ningún sistema real de la UNSCH.
"""

from typing import Any

ESTUDIANTES: dict[str, dict[str, Any]] = {
    # Egresado con estudios aprobados: puede solicitar el bachiller.
    "DEMO-0001": {
        "codigo": "DEMO-0001",
        "dni": "90000002",
        "escuela_codigo": "DEMO-SIS",
        "estudios_aprobados": True,
        "creditos_aprobados": 220,
        "creditos_requeridos": 220,
        "curso_trabajo_investigacion_aprobado": True,
        "anio_primera_matricula": 2019,
        "anio_culminacion": 2024,
        "grado_bachiller": {"obtenido": False, "fecha_otorgamiento": None, "resolucion": None},
        "idioma": {"acreditado": True, "fuente": "ESCUELA", "idioma": "Inglés"},
    },
    # Estudiante que aún no aprueba el plan de estudios.
    "DEMO-0002": {
        "codigo": "DEMO-0002",
        "dni": "90000012",
        "escuela_codigo": "DEMO-SIS",
        "estudios_aprobados": False,
        "creditos_aprobados": 180,
        "creditos_requeridos": 220,
        "curso_trabajo_investigacion_aprobado": False,
        "anio_primera_matricula": 2020,
        "anio_culminacion": None,
        "grado_bachiller": {"obtenido": False, "fecha_otorgamiento": None, "resolucion": None},
        "idioma": {"acreditado": False, "fuente": "NINGUNA", "idioma": ""},
    },
}

# Estudiantes de los expedientes de demostración en distintas etapas (demo/datos_bachiller.py).
for _dni, _codigo, _escuela in (
    ("90000010", "DEMO-0010", "DEMO-CIV"),
    ("90000011", "DEMO-0011", "DEMO-SIS"),
    ("90000012", "DEMO-0012", "DEMO-SIS"),
    ("90000013", "DEMO-0013", "DEMO-SIS"),
    ("90000014", "DEMO-0014", "DEMO-SIS"),
):
    ESTUDIANTES[_codigo] = {
        **ESTUDIANTES["DEMO-0001"],
        "codigo": _codigo,
        "dni": _dni,
        "escuela_codigo": _escuela,
        "idioma": (
            {"acreditado": False, "fuente": "NINGUNA", "idioma": ""}
            if _escuela == "DEMO-CIV"
            else ESTUDIANTES["DEMO-0001"]["idioma"]
        ),
    }

RECIBOS: dict[str, dict[str, Any]] = {
    "REC-DEMO-0001": {
        "dni": "90000002",
        "concepto": "GRADO_BACHILLER",
        "monto": 150.0,
        "fecha_pago": "2026-11-20",
    },
    "REC-DEMO-0002": {
        "dni": "90000002",
        "concepto": "PROYECTO_TESIS",
        "monto": 80.0,
        "fecha_pago": "2026-11-21",
    },
}

# Recibos de los tesistas de demostración (Art. 15 c, 24 c, 29 b, 73 b): REC-DEMO-<dni>-<sufijo>.
for _dni in ("90000020", "90000021", "90000026"):
    for _sufijo, _concepto, _monto in (
        ("PT", "PROYECTO_TESIS", 80.0),
        ("RT", "REVISION_TESIS", 80.0),
        ("SU", "SUSTENTACION", 120.0),
        ("TI", "TITULO_PROFESIONAL", 200.0),
    ):
        RECIBOS[f"REC-DEMO-{_dni}-{_sufijo}"] = {
            "dni": _dni, "concepto": _concepto, "monto": _monto, "fecha_pago": "2026-12-01",
        }

CONCEPTOS = frozenset(
    {
        "GRADO_BACHILLER",
        "PROYECTO_TESIS",
        "REVISION_TESIS",
        "SUSTENTACION",
        "TITULO_PROFESIONAL",
    }
)

# Tesistas de demostración (titulación por tesis): egresados con el grado de bachiller.
# 90000026 (DEMO-0026): tesista DEMO independiente para recorrer la titulación completa.
for _dni, _codigo in (
    ("90000020", "DEMO-0020"), ("90000021", "DEMO-0021"), ("90000026", "DEMO-0026"),
):
    ESTUDIANTES[_codigo] = {
        **ESTUDIANTES["DEMO-0001"],
        "codigo": _codigo,
        "dni": _dni,
        "grado_bachiller": {
            "obtenido": True,
            "fecha_otorgamiento": "2026-06-30",
            "resolucion": "RCU-DEMO-0001-2026",
        },
    }
# Egresado sin grado de bachiller: no puede registrar un proyecto de tesis (FR-012).
ESTUDIANTES["DEMO-0022"] = {**ESTUDIANTES["DEMO-0001"], "codigo": "DEMO-0022", "dni": "90000025"}

# Personal docente (research R12; contracts/mock-servicios.yaml): fuente de verdad de condición,
# categoría y fechas de ingreso o de contrata ininterrumpida (Art. 20, 32). Ficticios; no se
# guardan en tablas locales. La antigüedad la calcula el adaptador a partir de las fechas.
DOCENTES: dict[str, dict[str, Any]] = {
    "90000006": {"condicion": "NOMBRADO", "categoria": "ASOCIADO", "fecha_ingreso": "2014-03-01",
                 "contrato_ininterrumpido_desde": None},
    "90000007": {"condicion": "NOMBRADO", "categoria": "PRINCIPAL", "fecha_ingreso": "2006-03-01",
                 "contrato_ininterrumpido_desde": None},
    "90000022": {"condicion": "NOMBRADO", "categoria": "AUXILIAR", "fecha_ingreso": "2020-03-01",
                 "contrato_ininterrumpido_desde": None},
    # Contratado desde agosto de 2025: menos de dos años de contrata (sin perfil de asesor).
    "90000023": {"condicion": "CONTRATADO", "categoria": "AUXILIAR", "fecha_ingreso": "2025-08-01",
                 "contrato_ininterrumpido_desde": "2025-08-01"},
}
for _dni, _docente in DOCENTES.items():
    _docente.update({"dni": _dni, "facultad_codigo": "DEMO-FI", "activo": True})
