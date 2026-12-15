"""Procedimiento TITULACION_TESIS (T103; data-model §5.2; research R18).

Un solo expediente con estado general por fase y cuatro subprocesos que se abren en orden:
PROYECTO → EJECUCION → SUSTENTACION → TRAMITE_TITULO (uno por integrante). El estado general
cambia solo como efecto posterior de una transición de subproceso ejecutada por un usuario.
No hay estado general de cierre o archivo (spec, aspectos 7 y 15).
"""

PROCEDIMIENTO = "TITULACION_TESIS"

BORRADOR = "BORRADOR"
EN_PROYECTO = "EN_PROYECTO"
EN_EJECUCION = "EN_EJECUCION"
EN_SUSTENTACION = "EN_SUSTENTACION"
EN_TRAMITE_TITULO = "EN_TRAMITE_TITULO"
CONCLUIDO = "CONCLUIDO"

ESTADOS_GENERALES = frozenset(
    {BORRADOR, EN_PROYECTO, EN_EJECUCION, EN_SUSTENTACION, EN_TRAMITE_TITULO, CONCLUIDO}
)
ESTADOS_GENERALES_FINALES = frozenset({CONCLUIDO})
