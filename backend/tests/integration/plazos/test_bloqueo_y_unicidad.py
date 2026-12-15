"""Bloqueo, unicidad y errores por etapa de `revisar_plazos` contra PostgreSQL (T114; research R7,
R19; data-model §6).

- Una segunda ejecución simultánea termina OMITIDA_EN_CURSO por `pg_try_advisory_lock`.
- Aunque falle el bloqueo (dos ejecuciones a la vez sin él, cada una con su conexión), las
  restricciones de unicidad `AlertaPlazo (etapa, tipo)`, `(subproceso, tipo)` y
  `Notificacion (destinatario, alerta)` impiden los duplicados.
- Un error de la base en una etapa deshace solo esa etapa (su alerta y sus notificaciones), no
  las demás, y queda en `EjecucionTarea.error`; la siguiente ejecución completa lo pendiente.

Son pruebas transaccionales: necesitan confirmaciones reales (varias conexiones y restricciones
diferidas que PostgreSQL comprueba al confirmar). Usan la base de pruebas, nunca la de la demo.
"""

import threading
from collections.abc import Callable
from typing import Any
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection, connections, transaction

from modulos.compartido.infraestructura.modelos import EjecucionTarea
from modulos.compartido.infraestructura.tareas import CLAVES, ejecutar_tarea
from modulos.expedientes.infraestructura.modelos import Etapa, Expediente, Subproceso
from modulos.notificaciones.infraestructura.modelos import Notificacion
from modulos.plazos.infraestructura.modelos import AlertaPlazo
from modulos.plazos.infraestructura.repositorio import RepositorioPlazosOrm
from modulos.plazos.infraestructura.tarea import revisar
from tests.integration.plazos.test_revisar_plazos import (  # noqa: F401 - fixtures
    AHORA,
    datos,
    estados,
    reloj_fijo,
)

pytestmark = pytest.mark.django_db(transaction=True)
# Del escenario `datos`: VENCIDO en dos etapas y POR_VENCER en una; 7 notificaciones.
ALERTAS, NOTIFICACIONES = 3, 7
REVISAR = EjecucionTarea.Tarea.REVISAR_PLAZOS


def claves_alertas() -> list[tuple[Any, str]]:
    return sorted((str(a.etapa_id), a.tipo) for a in AlertaPlazo.objects.all())


def claves_notificaciones() -> list[tuple[Any, Any]]:
    return sorted(
        (str(n.destinatario_id), str(n.alerta_id))
        for n in Notificacion.objects.filter(alerta__isnull=False)
    )


def sin_bloqueo() -> EjecucionTarea:
    """Ejecuta el cuerpo de la tarea como si el bloqueo hubiera fallado (sin tomarlo)."""
    ejecucion = EjecucionTarea.objects.create(
        tarea=REVISAR, inicio=AHORA, estado=EjecucionTarea.Estado.EN_CURSO
    )
    resultado = revisar(ejecucion)
    ejecucion.estado = (
        EjecucionTarea.Estado.FALLIDA if resultado.errores else EjecucionTarea.Estado.EXITOSA
    )
    ejecucion.alertas_registradas = resultado.alertas_registradas
    ejecucion.notificaciones_creadas = resultado.notificaciones_creadas
    ejecucion.error = "\n".join(resultado.errores)
    ejecucion.save()
    return ejecucion


def en_paralelo(tarea: Callable[[], EjecucionTarea], veces: int = 2) -> list[EjecucionTarea]:
    """Lanza `veces` hilos que empiezan a la vez, cada uno con su propia conexión."""
    barrera = threading.Barrier(veces)
    resultados: list[EjecucionTarea] = []
    errores: list[BaseException] = []

    def hilo() -> None:
        try:
            barrera.wait(timeout=10)
            resultados.append(tarea())
        except BaseException as error:  # noqa: BLE001 - se informa en la aserción
            errores.append(error)
        finally:
            connection.close()

    hilos = [threading.Thread(target=hilo) for _ in range(veces)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(timeout=60)
    assert not errores, errores
    return resultados


# --- Bloqueo consultivo -----------------------------------------------------------------------


def test_segunda_ejecucion_simultanea_se_omite(datos: dict[str, Any]) -> None:  # noqa: F811
    otra = connections.create_connection("default")
    try:
        with otra.cursor() as cursor:  # otra ejecución retiene el bloqueo
            cursor.execute("SELECT pg_advisory_lock(%s)", [CLAVES[REVISAR]])
        omitida = ejecutar_tarea(REVISAR, revisar)
        assert omitida.estado == EjecucionTarea.Estado.OMITIDA_EN_CURSO
        assert AlertaPlazo.objects.count() == 0 and Notificacion.objects.count() == 0
    finally:
        otra.close()  # cerrar la conexión libera el bloqueo de sesión
    hecha = ejecutar_tarea(REVISAR, revisar)
    assert hecha.estado == EjecucionTarea.Estado.EXITOSA
    assert hecha.alertas_registradas == ALERTAS


def test_dos_comandos_a_la_vez_registran_una_sola_vez(datos: dict[str, Any]) -> None:  # noqa: F811
    def comando() -> EjecucionTarea:
        call_command("revisar_plazos", stdout=None)
        return EjecucionTarea.objects.order_by("-inicio", "-id").first()  # type: ignore[return-value]

    en_paralelo(comando)
    assert AlertaPlazo.objects.count() == ALERTAS
    assert Notificacion.objects.filter(alerta__isnull=False).count() == NOTIFICACIONES
    finales = set(EjecucionTarea.objects.values_list("estado", flat=True))
    assert finales <= {EjecucionTarea.Estado.EXITOSA, EjecucionTarea.Estado.OMITIDA_EN_CURSO}


# --- Unicidad sin bloqueo -----------------------------------------------------------------------


def test_sin_bloqueo_dos_ejecuciones_simultaneas_no_duplican(datos: dict[str, Any]) -> None:  # noqa: F811
    antes = estados()
    ejecuciones = en_paralelo(sin_bloqueo)
    assert len(ejecuciones) == 2
    # Los intentos repetidos chocan con la unicidad y se ignoran: no es un error.
    assert all(e.estado == EjecucionTarea.Estado.EXITOSA for e in ejecuciones), [
        e.error for e in ejecuciones
    ]
    assert sum(e.alertas_registradas or 0 for e in ejecuciones) == ALERTAS
    assert sum(e.notificaciones_creadas or 0 for e in ejecuciones) == NOTIFICACIONES
    alertas, notificaciones = claves_alertas(), claves_notificaciones()
    assert len(alertas) == len(set(alertas)) == ALERTAS
    assert len(notificaciones) == len(set(notificaciones)) == NOTIFICACIONES
    assert estados() == antes  # tampoco cambia ningún estado
    # Una tercera ejecución sin bloqueo tampoco agrega nada.
    tercera = sin_bloqueo()
    assert (tercera.alertas_registradas, tercera.notificaciones_creadas) == (0, 0)
    assert claves_alertas() == alertas and claves_notificaciones() == notificaciones


def test_las_restricciones_de_la_base_rechazan_duplicados(datos: dict[str, Any]) -> None:  # noqa: F811
    """Inserción directa, sin el caso de uso ni el adaptador: la última barrera es la base."""
    ejecucion = EjecucionTarea.objects.create(
        tarea=REVISAR, inicio=AHORA, estado=EjecucionTarea.Estado.EXITOSA
    )
    etapa: Etapa = datos["vencida"]

    def alerta(**campos: Any) -> AlertaPlazo:
        return AlertaPlazo.objects.create(
            tipo="VENCIDO", vence=AHORA, detectada_en=AHORA, ejecucion=ejecucion, **campos
        )

    primera = alerta(etapa=etapa)
    with pytest.raises(IntegrityError), transaction.atomic():
        alerta(etapa=etapa)
    # La misma etapa con otro tipo sí se admite.
    AlertaPlazo.objects.create(tipo="POR_VENCER", vence=AHORA, detectada_en=AHORA,
                               ejecucion=ejecucion, etapa=etapa)

    expediente: Expediente = datos["expediente"]
    subproceso = Subproceso.objects.create(expediente=expediente, tipo="FASE", estado="EN_CURSO")
    alerta(subproceso=subproceso)
    with pytest.raises(IntegrityError), transaction.atomic():
        alerta(subproceso=subproceso)
    with pytest.raises(IntegrityError), transaction.atomic():  # ni etapa ni subproceso
        alerta()

    def notificacion() -> Notificacion:
        return Notificacion.objects.create(
            destinatario=datos["comision"], alerta=primera, tipo="VENCIDO", mensaje="Aviso.",
            expediente=expediente, etapa=etapa,
        )

    notificacion()
    with pytest.raises(IntegrityError), transaction.atomic():
        notificacion()
    # Las notificaciones de eventos (sin alerta) no tienen esa restricción.
    for _ in range(2):
        Notificacion.objects.create(destinatario=datos["comision"], tipo="DECISION",
                                    mensaje="Decisión.", expediente=expediente)


def test_el_adaptador_ignora_los_duplicados(datos: dict[str, Any]) -> None:  # noqa: F811
    ejecucion = EjecucionTarea.objects.create(
        tarea=REVISAR, inicio=AHORA, estado=EjecucionTarea.Estado.EN_CURSO
    )
    repo = RepositorioPlazosOrm(ejecucion)
    etapa = next(e for e in repo.etapas_con_plazo() if e.id == datos["vencida"].id)
    alerta_id = repo.registrar_alerta(etapa, "VENCIDO", AHORA)
    assert alerta_id is not None
    assert repo.registrar_alerta(etapa, "VENCIDO", AHORA) is None
    assert repo.notificar(datos["comision"].pk, alerta_id, "VENCIDO", "Aviso.", etapa) is True
    assert repo.notificar(datos["comision"].pk, alerta_id, "VENCIDO", "Aviso.", etapa) is False
    assert AlertaPlazo.objects.count() == 1 and Notificacion.objects.count() == 1


# --- Error en una etapa ------------------------------------------------------------------------


def test_error_de_la_base_en_una_etapa_no_deshace_las_demas(
    datos: dict[str, Any], monkeypatch: pytest.MonkeyPatch,  # noqa: F811
) -> None:
    """Un destinatario que no existe viola la clave foránea (diferida) al confirmar la etapa:
    PostgreSQL rechaza esa transacción completa y las demás etapas se guardan."""
    fallida: Etapa = datos["vencida"]
    original = RepositorioPlazosOrm.destinatarios

    def destinatarios(self: RepositorioPlazosOrm, etapa: Any) -> list[Any]:
        lista = original(self, etapa)
        return [*lista, uuid4()] if etapa.id == fallida.id else lista

    monkeypatch.setattr(RepositorioPlazosOrm, "destinatarios", destinatarios)
    antes = estados()
    ejecucion = ejecutar_tarea(REVISAR, revisar)

    assert ejecucion.estado == EjecucionTarea.Estado.FALLIDA
    assert f"Etapa {fallida.id}" in ejecucion.error and "IntegrityError" in ejecucion.error
    # La etapa con error no dejó ni su alerta ni sus notificaciones (todo o nada).
    assert not AlertaPlazo.objects.filter(etapa=fallida).exists()
    assert not Notificacion.objects.filter(etapa=fallida).exists()
    # Las demás sí se guardaron, y la ejecución lo cuenta.
    guardadas = {(a.etapa_id, a.tipo) for a in AlertaPlazo.objects.all()}
    assert guardadas == {(datos["por_vencer"].id, "POR_VENCER"),
                         (datos["jurado_vencida"].id, "VENCIDO")}
    assert ejecucion.alertas_registradas == ALERTAS - 1
    assert ejecucion.notificaciones_creadas == Notificacion.objects.count() == 5
    assert estados() == antes

    # Corregida la causa, la siguiente ejecución completa solo lo que faltaba.
    monkeypatch.setattr(RepositorioPlazosOrm, "destinatarios", original)
    siguiente = ejecutar_tarea(REVISAR, revisar)
    assert siguiente.estado == EjecucionTarea.Estado.EXITOSA
    assert (siguiente.alertas_registradas, siguiente.notificaciones_creadas) == (1, 2)
    assert AlertaPlazo.objects.count() == ALERTAS
    assert Notificacion.objects.count() == NOTIFICACIONES
