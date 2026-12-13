"""Concurrencia de transiciones y decisiones (T168; data-model §3, "Concurrencia e
integridad"; research R19). Hilos con conexiones reales a PostgreSQL y el procedimiento de
prueba inscrito; cada hilo confirma su propia transacción."""

import threading
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from django.db import IntegrityError, connection, transaction

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.compartido.dominio.errores import ErrorDominio
from modulos.expedientes.aplicacion.casos_uso import (
    AbrirSubproceso,
    AdjuntarDocumento,
    ArchivoNuevo,
    EjecutarTransicion,
    RegistrarDecision,
)
from modulos.expedientes.aplicacion.puertos import ExpedienteDatos
from modulos.expedientes.infraestructura.modelos import (
    Decision,
    Documento,
    Etapa,
    Expediente,
    RecepcionFisica,
    Subproceso,
)
from tests.apoyo_expedientes import PROC_SUB

from .conftest import Personas
from .utiles import actor, caso, llevar_a_comision, llevar_a_revision, pdf

FECHA = datetime(2026, 12, 1, 10, tzinfo=ZoneInfo("America/Lima"))
pytestmark = pytest.mark.django_db(transaction=True)


def en_paralelo(*tareas: Callable[[], Any]) -> list[Any]:
    """Ejecuta las tareas a la vez, cada una en su hilo y su conexión; devuelve el resultado o
    la excepción de cada una."""
    barrera = threading.Barrier(len(tareas))
    resultados: list[Any] = [None] * len(tareas)

    def correr(indice: int, tarea: Callable[[], Any]) -> None:
        try:
            barrera.wait()
            resultados[indice] = tarea()
        except Exception as error:  # noqa: BLE001
            resultados[indice] = error
        finally:
            connection.close()

    hilos = [threading.Thread(target=correr, args=(i, t)) for i, t in enumerate(tareas)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=60)
    return resultados


def codigos(resultados: list[Any]) -> list[str]:
    return sorted(r.codigo if isinstance(r, ErrorDominio) else "OK" for r in resultados)


def emitido(expediente_id: UUID, usuario: Any, numero: str,
            subproceso_id: UUID | None = None) -> UUID:
    return caso(AdjuntarDocumento).ejecutar(
        actor(usuario), expediente_id, "DICTAMEN", archivo=ArchivoNuevo(pdf(), "dictamen.pdf"),
        numero=numero, fecha_emision=FECHA.date(), subproceso_id=subproceso_id,
    ).id


def test_dos_transiciones_simultaneas_aplican_una(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA)
    derivar = lambda: caso(EjecutarTransicion).ejecutar(  # noqa: E731
        actor(personas.director), expediente.id, "DERIVAR"
    )
    assert codigos(en_paralelo(derivar, derivar)) == ["OK", "TRANSICION_NO_PERMITIDA"]
    assert Expediente.objects.get(pk=expediente.id).estado == "EN_COMISION"
    assert RegistroAuditoria.objects.filter(
        expediente_id=expediente.id, accion="TRANSICION"
    ).count() == 1
    assert Etapa.objects.filter(expediente_id=expediente.id, codigo="E_COMISION").count() == 1


def test_dos_decisiones_simultaneas_guardan_una(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_comision(expediente.id, personas.estudiante, personas.mesa, personas.director, FECHA)
    documento = emitido(expediente.id, personas.comision, "DIC-01")
    decidir = lambda: caso(RegistrarDecision).ejecutar(  # noqa: E731
        actor(personas.comision), expediente.id, "DICTAMEN_PRUEBA", "FAVORABLE", documento
    )
    assert codigos(en_paralelo(decidir, decidir)) == ["OK", "TRANSICION_NO_PERMITIDA"]
    assert Decision.objects.filter(expediente_id=expediente.id).count() == 1
    assert Expediente.objects.get(pk=expediente.id).estado == "APROBADO"


def test_bloqueo_retenido_mas_alla_del_limite_responde_expediente_ocupado(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas, settings: Any,
) -> None:
    settings.DB_LOCK_TIMEOUT = 1
    expediente = crear_expediente()
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA)
    bloqueado, liberar = threading.Event(), threading.Event()

    def retener() -> None:
        try:
            with transaction.atomic():
                Expediente.objects.select_for_update().get(pk=expediente.id)
                bloqueado.set()
                liberar.wait(timeout=10)
        finally:
            connection.close()

    hilo = threading.Thread(target=retener)
    hilo.start()
    assert bloqueado.wait(timeout=10)
    inicio = time.monotonic()
    try:
        with pytest.raises(ErrorDominio) as error:
            caso(EjecutarTransicion).ejecutar(actor(personas.director), expediente.id, "DERIVAR")
    finally:
        liberar.set()
        hilo.join()
    assert error.value.codigo == "EXPEDIENTE_OCUPADO"
    assert 0.9 <= time.monotonic() - inicio < 5
    assert Expediente.objects.get(pk=expediente.id).estado == "EN_REVISION"
    assert not RegistroAuditoria.objects.filter(
        expediente_id=expediente.id, accion="TRANSICION"
    ).exists()


def test_restricciones_de_la_base_sin_el_caso_de_uso(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_comision(expediente.id, personas.estudiante, personas.mesa, personas.director, FECHA)
    documento = Documento.objects.get(pk=emitido(expediente.id, personas.comision, "DIC-02"))
    etapa = Etapa.objects.get(expediente_id=expediente.id, codigo="E_COMISION")
    datos = {"expediente_id": expediente.id, "tipo": "DICTAMEN_PRUEBA", "resultado": "FAVORABLE",
             "documento": documento, "registrada_por": personas.comision,
             "rol_activo": "COMISION_DICTAMINADORA"}
    Decision.objects.create(etapa=etapa, **datos)
    with pytest.raises(IntegrityError), transaction.atomic():
        Decision.objects.create(etapa=etapa, **datos)
    recepcion = RecepcionFisica.objects.get(expediente_id=expediente.id)
    with pytest.raises(IntegrityError), transaction.atomic():
        RecepcionFisica.objects.create(
            expediente_id=expediente.id, tramite="TRAMITE_PRUEBA",
            numero_expediente_oficial=recepcion.numero_expediente_oficial,
            fecha_oficial=FECHA.replace(month=6), constancia=recepcion.constancia,
            registrado_por=personas.mesa,
        )


def test_un_documento_puede_respaldar_decisiones_de_dos_subprocesos(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente(PROC_SUB, personas.estudiante, personas.estudiante_2)
    subprocesos = [
        caso(AbrirSubproceso).ejecutar(actor(personas.director), expediente.id, "FASE_A",
                                       expediente.integrantes[n].id)
        for n in (0, 1)
    ]
    estudiantes = (personas.estudiante, personas.estudiante_2)
    for n, (sub, est) in enumerate(zip(subprocesos, estudiantes, strict=True)):
        llevar_a_comision(expediente.id, est, personas.mesa, personas.director, FECHA,
                          f"OF-30{n}", subproceso_id=sub)
    # Emitido en el primer subproceso; respalda las decisiones de ambos.
    documento = emitido(expediente.id, personas.comision, "RES-UNICA", subprocesos[0])
    for sub in subprocesos:
        caso(RegistrarDecision).ejecutar(
            actor(personas.comision), expediente.id, "DICTAMEN_PRUEBA", "FAVORABLE", documento,
            sub,
        )
    assert Decision.objects.filter(documento_id=documento).count() == 2
    assert set(Subproceso.objects.filter(expediente_id=expediente.id)
               .values_list("estado", flat=True)) == {"APROBADO"}


def test_acciones_sobre_subprocesos_distintos_no_se_interbloquean(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente(PROC_SUB, personas.estudiante, personas.estudiante_2)
    subprocesos = [
        caso(AbrirSubproceso).ejecutar(actor(personas.director), expediente.id, "FASE_A",
                                       expediente.integrantes[n].id)
        for n in (0, 1)
    ]
    estudiantes = (personas.estudiante, personas.estudiante_2)
    for n, (sub, est) in enumerate(zip(subprocesos, estudiantes, strict=True)):
        llevar_a_revision(expediente.id, est, personas.mesa, FECHA, f"OF-31{n}",
                          subproceso_id=sub)

    def derivar(sub: UUID) -> Callable[[], None]:
        return lambda: caso(EjecutarTransicion).ejecutar(
            actor(personas.director), expediente.id, "DERIVAR", sub
        )

    inicio = time.monotonic()
    assert codigos(en_paralelo(*(derivar(s) for s in subprocesos))) == ["OK", "OK"]
    assert time.monotonic() - inicio < 10
    assert set(Subproceso.objects.filter(expediente_id=expediente.id)
               .values_list("estado", flat=True)) == {"EN_COMISION"}
    assert RegistroAuditoria.objects.filter(
        expediente_id=expediente.id, accion="TRANSICION"
    ).count() == 2
