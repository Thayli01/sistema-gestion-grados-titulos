"""Inscripción del procedimiento de bachiller en el núcleo de expedientes (T069; research R2).

Lo llama `BachillerConfig.ready()`. `expedientes` nunca importa `bachiller`.
"""

from modulos.expedientes.aplicacion.puertos import DefinicionProcedimiento, ReglaDecision
from modulos.expedientes.aplicacion.registro import REGISTRO, RegistroProcedimientos

from ..dominio.procedimiento import (
    ACTO_FACULTAD,
    ACUERDO_CU,
    CONFORMIDAD,
    DICTAMEN,
    PROCEDIMIENTO,
    REGISTRAN,
    maquina_bachiller,
)
from .verificadores import VerificadorReciboPago, VerificadorSituacionAcademica

ESTADOS_DECISION = {
    DICTAMEN: "EN_COMISION",
    ACTO_FACULTAD: "EN_FACULTAD",
    CONFORMIDAD: "EN_UNIDAD_CGT",
    ACUERDO_CU: "EN_CONSEJO_UNIVERSITARIO",
}


def definicion_bachiller() -> DefinicionProcedimiento:
    return DefinicionProcedimiento(
        PROCEDIMIENTO,
        maquina=maquina_bachiller(),
        decisiones=tuple(
            ReglaDecision(tipo, REGISTRAN[tipo], frozenset({estado}))
            for tipo, estado in ESTADOS_DECISION.items()
        ),
    )


def inscribir(registro: RegistroProcedimientos = REGISTRO) -> None:
    registro.inscribir_definicion(definicion_bachiller())
    registro.inscribir_verificador("BAC_RECIBO_PAGO", VerificadorReciboPago())
    registro.inscribir_verificador("BAC_SITUACION_ACADEMICA", VerificadorSituacionAcademica())
