"""Máquina del subproceso SUSTENTACION (data-model §5.2; FR-017–FR-019; Art. 28–45).

    EXPEDITO_SUSTENTACION ─(solicita)─▶ PENDIENTE_RECEPCION_FISICA ─(Mesa)─▶ POR_PROGRAMAR
    POR_PROGRAMAR ─(el Decano programa)─▶ SUSTENTACION_PROGRAMADA
    SUSTENTACION_PROGRAMADA ─(cierre de la calificación)─▶ APROBADO | APROBADO_CON_OBSERVACIONES
                                                           | DESAPROBADO | REQUIERE_NUEVO_PROYECTO
    APROBADO_CON_OBSERVACIONES ─(el jurado da conformidad a la subsanación)─▶ APROBADO [15 d.h.]
    DESAPROBADO (1.er intento) ─(el Decano programa una nueva fecha)─▶ SUSTENTACION_PROGRAMADA
    APROBADO ─🔒 acto resolutivo + URL del repositorio─▶ SUSTENTACION_CONCLUIDA
                (concluye SUSTENTACION; abre un TRAMITE_TITULO por integrante)

Las transiciones sin roles (PROGRAMAR, REPROGRAMAR y las del resultado) no se ofrecen como
acciones genéricas: solo las ejecutan los casos de uso de sustentación, que validan antes la
programación y las calificaciones (`AplicarTransicionDelProcedimiento`).

POR_PROGRAMAR es el estado entre la recepción de la solicitud y la programación, que el
diagrama de data-model §5.2 resume en una sola flecha.

Segundo desaprobado (Art. 45): REQUIERE_NUEVO_PROYECTO es un resultado académico. El sistema no
cierra el expediente ni crea uno nuevo (spec, aspecto 15).
"""

from modulos.expedientes.dominio.maquina_estados import (
    DefinicionEtapa,
    Estado,
    EventoInicioPlazo,
    MaquinaEstados,
    ReglaPlazo,
    TipoTransicion,
    Transicion,
)

from ...dominio.roles import DECANO, ESTUDIANTE, JURADO, MESA, PERSONAL

SUBPROCESO = "SUSTENTACION"
TRAMITE = "SOLICITUD_SUSTENTACION"
PLAZO_SUSTENTAR = "TESIS_SUSTENTAR"
PLAZO_SUBSANACION = "SUST_SUBSANACION"

APROBACION = "APROBACION_SUSTENTACION"
REGISTRAN = {APROBACION: frozenset({DECANO, PERSONAL})}
ESTADOS_DECISION = {APROBACION: "APROBADO"}

# Transiciones internas (sin roles) que ejecutan los casos de uso de sustentación.
PROGRAMAR = "PROGRAMAR"
REPROGRAMAR = "REPROGRAMAR"
RESULTADO = {
    "APROBADO": "RESULTADO_APROBADO",
    "APROBADO_CON_OBSERVACIONES": "RESULTADO_CON_OBSERVACIONES",
    "DESAPROBADO": "RESULTADO_DESAPROBADO",
    "REQUIERE_NUEVO_PROYECTO": "RESULTADO_NUEVO_PROYECTO",
}


def maquina_sustentacion() -> MaquinaEstados:
    T = TipoTransicion
    etapas = [
        DefinicionEtapa(
            "SUS_SOLICITUD",
            "Solicitud de sustentación",
            ESTUDIANTE,
            ReglaPlazo(EventoInicioPlazo.TRANSICION, PLAZO_SUSTENTAR),
        ),
        DefinicionEtapa("SUS_RECEPCION", "Recepción física de la solicitud", MESA),
        DefinicionEtapa("SUS_PROGRAMACION", "Programación de la sustentación", DECANO),
        DefinicionEtapa("SUS_ACTO", "Sustentación y calificación", JURADO),
        DefinicionEtapa(
            "SUS_SUBSANACION",
            "Subsanación de observaciones de la sustentación",
            ESTUDIANTE,
            ReglaPlazo(EventoInicioPlazo.TRANSICION, PLAZO_SUBSANACION),
        ),
        DefinicionEtapa(
            "SUS_RESOLUCION", "Acto resolutivo de aprobación de la sustentación", DECANO
        ),
    ]
    estados = [
        Estado("EXPEDITO_SUSTENTACION", "SUS_SOLICITUD"),
        Estado("PENDIENTE_RECEPCION_FISICA", "SUS_RECEPCION", tramite_recepcion=TRAMITE),
        Estado("POR_PROGRAMAR", "SUS_PROGRAMACION"),
        Estado("SUSTENTACION_PROGRAMADA", "SUS_ACTO"),
        Estado("APROBADO_CON_OBSERVACIONES", "SUS_SUBSANACION"),
        Estado("DESAPROBADO", "SUS_PROGRAMACION"),
        Estado("APROBADO", "SUS_RESOLUCION"),
        Estado("SUSTENTACION_CONCLUIDA", final=True),
        Estado("REQUIERE_NUEVO_PROYECTO", final=True),
    ]
    transiciones = [
        Transicion(
            "SOLICITAR",
            "EXPEDITO_SUSTENTACION",
            "PENDIENTE_RECEPCION_FISICA",
            frozenset({ESTUDIANTE}),
            T.ENVIO,
            etiqueta="Solicitar sustentación",
        ),
        Transicion(
            "RECIBIR",
            "PENDIENTE_RECEPCION_FISICA",
            "POR_PROGRAMAR",
            frozenset({MESA}),
            T.RECEPCION,
            etiqueta="Registrar recepción física",
        ),
        Transicion(
            PROGRAMAR, "POR_PROGRAMAR", "SUSTENTACION_PROGRAMADA", etiqueta="Programar sustentación"
        ),
        Transicion(
            REPROGRAMAR,
            "DESAPROBADO",
            "SUSTENTACION_PROGRAMADA",
            etiqueta="Programar nueva fecha de sustentación",
        ),
        *(
            Transicion(
                accion,
                "SUSTENTACION_PROGRAMADA",
                destino,
                etiqueta="Registrar resultado de la sustentación",
            )
            for destino, accion in RESULTADO.items()
        ),
        Transicion(
            "CONFORMIDAD_SUBSANACION",
            "APROBADO_CON_OBSERVACIONES",
            "APROBADO",
            frozenset({JURADO}),
            etiqueta="Dar conformidad a la subsanación de observaciones",
        ),
        Transicion(
            "CONCLUIR",
            "APROBADO",
            "SUSTENTACION_CONCLUIDA",
            tipo=T.DECISION,
            tipo_decision=APROBACION,
            resultado="FAVORABLE",
            etiqueta="Registrar acto resolutivo de aprobación de la sustentación",
        ),
    ]
    return MaquinaEstados(SUBPROCESO, "EXPEDITO_SUSTENTACION", estados, etapas, transiciones)
