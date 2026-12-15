"""Bandeja de expedientes (FR-004; data-model §3, "Identificación en las respuestas de lectura";
research R4): filtros, paginación y resultados vacíos resueltos en PostgreSQL, con el ámbito del
rol activo. Usa el procedimiento de prueba inscrito."""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from modulos.catalogos.infraestructura.modelos import EscuelaProfesional
from modulos.expedientes.aplicacion.casos_uso import (
    AbrirSubproceso,
    ConsultarBandeja,
    CrearExpediente,
)
from modulos.expedientes.aplicacion.puertos import ExpedienteDatos, FilaBandeja, FiltroBandeja
from modulos.expedientes.infraestructura.modelos import Etapa, Expediente
from modulos.identidad.infraestructura.modelos import Rol, Usuario
from tests.apoyo_expedientes import PROC_SIMPLE, PROC_SUB

from .conftest import Personas
from .utiles import actor, caso, cliente_de, llevar_a_revision

FECHA = datetime(2026, 12, 1, 10, tzinfo=ZoneInfo("America/Lima"))
pytestmark = pytest.mark.django_db


def bandeja(usuario: Usuario, **filtro: Any) -> tuple[int, list[FilaBandeja]]:
    return caso(ConsultarBandeja).ejecutar(actor(usuario), FiltroBandeja(**filtro))


def ids(filas: list[FilaBandeja]) -> list[UUID]:
    return [f.expediente.id for f in filas]


def test_filtros_de_procedimiento_estado_y_busqueda(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    borradores = [crear_expediente() for _ in range(2)]
    revisado = crear_expediente()
    llevar_a_revision(revisado.id, personas.estudiante, personas.mesa, FECHA, "OF-777")
    con_fases = crear_expediente(PROC_SUB)
    director = personas.director

    total, filas = bandeja(director, procedimiento=PROC_SIMPLE)
    assert total == 3 and set(ids(filas)) == {e.id for e in [*borradores, revisado]}
    assert ids(bandeja(director, procedimiento=PROC_SUB)[1]) == [con_fases.id]
    assert ids(bandeja(director, estado="EN_REVISION")[1]) == [revisado.id]
    assert ids(bandeja(director, estado="EN_FASE_A")[1]) == [con_fases.id]
    assert ids(bandeja(director, buscar="OF-777")[1]) == [revisado.id]
    assert ids(bandeja(director, buscar=borradores[0].codigo)[1]) == [borradores[0].id]
    assert bandeja(director, buscar="tesista uno")[0] == 4  # nombres del integrante
    assert bandeja(director, buscar="Ficticia")[0] == 4  # apellido paterno
    assert bandeja(director, procedimiento=PROC_SIMPLE, estado="EN_REVISION",
                   buscar="OF-777")[0] == 1


def test_filtros_de_subproceso_usan_el_estado_y_la_etapa_de_cada_fase(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente(PROC_SUB, personas.estudiante, personas.estudiante_2)
    primero, segundo = (
        caso(AbrirSubproceso).ejecutar(actor(personas.director), expediente.id, "FASE_A",
                                       expediente.integrantes[n].id)
        for n in (0, 1)
    )
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA, "OF-901",
                      subproceso_id=primero)
    director = personas.director

    total, filas = bandeja(director, subproceso="FASE_A")
    assert total == 2 and {f.subproceso.id for f in filas if f.subproceso} == {primero, segundo}
    assert bandeja(director, subproceso="FASE_B") == (0, [])
    (fila,) = bandeja(director, estado="EN_REVISION")[1]
    assert fila.subproceso is not None and fila.subproceso.id == primero
    assert fila.numero_expediente_oficial == "OF-901"
    # Con fases abiertas, el estado general no produce una fila propia.
    assert bandeja(director, estado="EN_FASE_A") == (0, [])
    # El estudiante solo ve la fila de su fase.
    (propia,) = bandeja(personas.estudiante)[1]
    assert propia.subproceso is not None and propia.subproceso.id == primero


def test_filtro_de_vencidos_es_la_condicion_calculada(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    vencido, al_dia, completado = (crear_expediente() for _ in range(3))
    for n, expediente in enumerate((vencido, al_dia, completado)):
        llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA, f"OF-80{n}")
    sin_plazo = crear_expediente()  # BORRADOR: etapa sin vencimiento
    ahora = timezone.now()
    revision = Etapa.objects.filter(codigo="E_REVISION")
    revision.filter(expediente_id=vencido.id).update(vence=ahora - timedelta(days=1))
    revision.filter(expediente_id=al_dia.id).update(vence=ahora + timedelta(days=30))
    revision.filter(expediente_id=completado.id).update(
        vence=ahora - timedelta(days=1), estado="COMPLETADA"
    )

    total, filas = bandeja(personas.director, vencidos=True)
    assert (total, ids(filas)) == (1, [vencido.id])
    assert filas[0].etapa is not None and filas[0].etapa.codigo == "E_REVISION"
    assert set(ids(bandeja(personas.director, vencidos=False)[1])) == {
        al_dia.id, completado.id, sin_plazo.id
    }
    respuesta = cliente_de(personas.director).get("/api/v1/expedientes", {"vencidos": "true"})
    assert respuesta.status_code == 200
    assert [(f["id"], f["vencida"]) for f in respuesta.json()["resultados"]] == [
        (str(vencido.id), True)
    ]


def test_paginacion_en_la_base_sin_cargar_todos_los_expedientes(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    for _ in range(3):
        crear_expediente()
    with CaptureQueriesContext(connection) as pocas:
        assert bandeja(personas.director)[0] == 3
    for _ in range(20):
        crear_expediente()
    with CaptureQueriesContext(connection) as muchas:
        total, primera = bandeja(personas.director)
    # Mismo número de consultas con 3 o 23 expedientes; la de filas lleva UNION ALL y LIMIT.
    assert len(muchas) == len(pocas)
    filas_sql = [q["sql"] for q in muchas if "UNION ALL" in q["sql"]]
    assert len(filas_sql) == 1 and "LIMIT 20" in filas_sql[0]

    segunda = bandeja(personas.director, pagina=2)
    tercera = bandeja(personas.director, pagina=3)
    assert (total, len(primera), segunda[0], len(segunda[1])) == (23, 20, 23, 3)
    assert tercera == (23, [])
    todos = ids(primera) + ids(segunda[1])
    esperado = list(
        Expediente.objects.order_by("-creado_en", "id").values_list("id", flat=True)
    )
    assert todos == esperado and len(set(todos)) == 23


def test_resultados_vacios(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    director = cliente_de(personas.director)
    assert director.get("/api/v1/expedientes").json() == {"total": 0, "resultados": []}
    crear_expediente()
    for filtro in ({"estado": "INEXISTENTE"}, {"buscar": "sin-coincidencias"},
                   {"procedimiento": PROC_SUB}, {"subproceso": "FASE_A"}, {"vencidos": "true"}):
        respuesta = director.get("/api/v1/expedientes", filtro)
        assert respuesta.json() == {"total": 0, "resultados": []}, filtro
    fuera = director.get("/api/v1/expedientes", {"pagina": 5}).json()
    assert fuera == {"total": 1, "resultados": []}
    invalida = director.get("/api/v1/expedientes", {"pagina": 0})
    assert invalida.status_code == 400 and invalida.json()["codigo"] == "DATOS_INVALIDOS"


def test_no_muestra_expedientes_de_otra_escuela_ni_de_otra_facultad(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas,
    crear_usuario: Callable[..., Usuario], otra_escuela: EscuelaProfesional,
) -> None:
    propio = crear_expediente()
    llevar_a_revision(propio.id, personas.estudiante, personas.mesa, FECHA, "OF-990")
    ajeno = caso(CrearExpediente).ejecutar(
        actor(personas.ajeno), PROC_SIMPLE, otra_escuela.pk, [personas.ajeno.pk]
    )
    director_otra = crear_usuario({"rol": Rol.DIRECTOR_ESCUELA, "escuela": otra_escuela})
    comision_otra = crear_usuario(
        {"rol": Rol.COMISION_DICTAMINADORA, "facultad": otra_escuela.facultad}
    )

    for usuario in (personas.director, personas.comision, personas.decano, personas.estudiante):
        assert ids(bandeja(usuario)[1]) == [propio.id], usuario
        # Ni filtros ni búsqueda abren el ámbito.
        assert bandeja(usuario, buscar=ajeno.codigo) == (0, [])
        assert bandeja(usuario, estado="BORRADOR") == (0, [])
    for usuario in (director_otra, comision_otra, personas.ajeno):
        assert ids(bandeja(usuario)[1]) == [ajeno.id], usuario
        assert bandeja(usuario, buscar="OF-990") == (0, [])
        assert bandeja(usuario, estado="EN_REVISION") == (0, [])
    assert bandeja(personas.estudiante_2) == (0, [])
    api = cliente_de(director_otra).get("/api/v1/expedientes").json()
    assert [f["id"] for f in api["resultados"]] == [str(ajeno.id)] and api["total"] == 1


def test_fase_no_registrada_responde_tipo_no_registrado(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    """T108: el filtro `subproceso` solo admite fases inscritas (vocabulario extensible, R2)."""
    crear_expediente()
    director = cliente_de(personas.director)
    respuesta = director.get("/api/v1/expedientes", {"subproceso": "FASE_INVENTADA"})
    assert respuesta.status_code == 400 and respuesta.json()["codigo"] == "TIPO_NO_REGISTRADO"
    otro = director.get("/api/v1/expedientes",
                        {"procedimiento": "BACHILLER", "subproceso": "FASE_A"})
    assert otro.status_code == 400
    assert director.get("/api/v1/expedientes", {"subproceso": "FASE_A"}).status_code == 200
