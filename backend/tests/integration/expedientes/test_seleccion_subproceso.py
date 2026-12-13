"""Selección del subproceso en las acciones genéricas (T046; data-model §3, "Selección del
subproceso" e "Identificación en las respuestas de lectura"), con la máquina y los subprocesos
de prueba (FASE_A por integrante, como el modelo provisional del aspecto 16)."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from modulos.expedientes.aplicacion.casos_uso import AbrirSubproceso, EnviarExpediente
from modulos.expedientes.aplicacion.puertos import ExpedienteDatos
from modulos.expedientes.infraestructura.modelos import Documento, Subproceso
from tests.apoyo_expedientes import PROC_SUB

from .conftest import Personas
from .utiles import (
    actor,
    adjuntar,
    adjuntar_requisitos,
    caso,
    cliente_de,
    emitir,
    llevar_a_revision,
    recibir,
)

FECHA = datetime(2026, 12, 1, 10, tzinfo=ZoneInfo("America/Lima"))
pytestmark = pytest.mark.django_db


def abrir(expediente: ExpedienteDatos, usuario: object, integrante: int | None) -> UUID:
    integrante_id = expediente.integrantes[integrante].id if integrante is not None else None
    return caso(AbrirSubproceso).ejecutar(
        actor(usuario), expediente.id, "FASE_A", integrante_id  # type: ignore[arg-type]
    )


@pytest.fixture
def grupal(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> tuple[ExpedienteDatos, UUID, UUID]:
    expediente = crear_expediente(PROC_SUB, personas.estudiante, personas.estudiante_2)
    return expediente, abrir(expediente, personas.director, 0), abrir(
        expediente, personas.director, 1
    )


def test_abrir_subproceso_es_idempotente(
    grupal: tuple[ExpedienteDatos, UUID, UUID], personas: Personas
) -> None:
    expediente, primero, _ = grupal
    assert abrir(expediente, personas.director, 0) == primero
    assert Subproceso.objects.filter(expediente_id=expediente.id).count() == 2


def test_con_varios_subprocesos_abiertos_subproceso_id_es_obligatorio(
    grupal: tuple[ExpedienteDatos, UUID, UUID], personas: Personas
) -> None:
    expediente, _, _ = grupal
    base = f"/api/v1/expedientes/{expediente.id}"
    estudiante, director = cliente_de(personas.estudiante), cliente_de(personas.director)
    documento = emitir(cliente_de(personas.comision), expediente.id,
                       subproceso_id=str(grupal[1]))
    respuestas = [
        adjuntar(estudiante, expediente.id, tipo_requisito="REQ_FASE_A"),
        estudiante.post(f"{base}/enviar", {}, format="json"),
        director.post(f"{base}/transiciones", {"accion": "DERIVAR"}, format="json"),
        director.post(f"{base}/observaciones", {"observaciones": ["Falta firma"]},
                      format="json"),
        cliente_de(personas.comision).post(
            f"{base}/decisiones",
            {"tipo": "DICTAMEN_PRUEBA", "resultado": "FAVORABLE", "documento_id": documento},
            format="json",
        ),
        recibir(cliente_de(personas.mesa), expediente.id, "OF-200", FECHA),
    ]
    for respuesta in respuestas:
        assert respuesta.status_code == 400, respuesta.content
        assert respuesta.json()["codigo"] == "SUBPROCESO_REQUERIDO"


def test_subproceso_de_otro_expediente_o_de_otro_integrante(
    grupal: tuple[ExpedienteDatos, UUID, UUID], personas: Personas,
    crear_expediente: Callable[..., ExpedienteDatos],
) -> None:
    expediente, propio, del_otro = grupal
    otro = crear_expediente(PROC_SUB, personas.estudiante)
    ajeno = abrir(otro, personas.director, None)
    estudiante = cliente_de(personas.estudiante)
    fuera = adjuntar(estudiante, expediente.id, tipo_requisito="REQ_FASE_A",
                     subproceso_id=str(ajeno))
    assert fuera.status_code == 403 and fuera.json()["codigo"] == "ACCESO_DENEGADO"
    de_otro = adjuntar(estudiante, expediente.id, tipo_requisito="REQ_FASE_A",
                       subproceso_id=str(del_otro))
    assert de_otro.status_code == 403
    propio_ok = adjuntar(estudiante, expediente.id, tipo_requisito="REQ_FASE_A",
                         subproceso_id=str(propio))
    assert propio_ok.status_code == 201
    assert propio_ok.json()["subproceso_id"] == str(propio)
    assert Documento.objects.get(pk=propio_ok.json()["id"]).subproceso_id == propio


def test_con_un_solo_subproceso_abierto_puede_omitirse(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente(PROC_SUB, personas.estudiante)
    unico = abrir(expediente, personas.director, None)
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA,
                      subproceso_id=unico)
    director = cliente_de(personas.director)
    observadas = director.post(f"/api/v1/expedientes/{expediente.id}/observaciones",
                               {"observaciones": ["Observación ficticia"]}, format="json")
    assert observadas.status_code == 201 and observadas.json()[0]["subproceso_id"] == str(unico)
    assert Subproceso.objects.get(pk=unico).estado == "OBSERVADO"
    # Sin subproceso_id también en la carga y el envío de otro expediente con uno solo abierto.
    segundo = crear_expediente(PROC_SUB, personas.estudiante)
    abrir(segundo, personas.director, None)
    estudiante = cliente_de(personas.estudiante)
    assert adjuntar(estudiante, segundo.id, tipo_requisito="REQ_FASE_A").status_code == 201
    enviado = estudiante.post(f"/api/v1/expedientes/{segundo.id}/enviar", {}, format="json")
    assert enviado.status_code == 200, enviado.content
    assert enviado.json()["subprocesos"][0]["estado"] == "PENDIENTE_RECEPCION"


def test_lecturas_indican_el_subproceso(
    grupal: tuple[ExpedienteDatos, UUID, UUID], personas: Personas
) -> None:
    expediente, primero, segundo = grupal
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA, "OF-201",
                      subproceso_id=primero)
    adjuntar_requisitos(expediente.id, personas.estudiante_2, "REQ_FASE_A",
                        subproceso_id=segundo)
    caso(EnviarExpediente).ejecutar(actor(personas.estudiante_2), expediente.id, segundo)
    cliente_de(personas.director).post(
        f"/api/v1/expedientes/{expediente.id}/observaciones",
        {"observaciones": ["Observación ficticia"], "subproceso_id": str(primero)},
        format="json",
    )

    filas = cliente_de(personas.director).get("/api/v1/expedientes").json()["resultados"]
    assert sorted(f["subproceso_id"] for f in filas) == sorted([str(primero), str(segundo)])
    assert all(f["integrante"] for f in filas)
    pendientes = cliente_de(personas.mesa).get("/api/v1/mesa-partes/pendientes").json()
    assert [f["subproceso_id"] for f in pendientes] == [str(segundo)]

    detalle = cliente_de(personas.director).get(f"/api/v1/expedientes/{expediente.id}").json()
    assert detalle["subproceso_id"] is None  # dos abiertos: el expediente no tiene etapa única
    assert {e["subproceso_id"] for e in detalle["etapas"]} == {str(primero), str(segundo)}
    assert [o["subproceso_id"] for o in detalle["observaciones_pendientes"]] == [str(primero)]

    propio = cliente_de(personas.estudiante).get(f"/api/v1/expedientes/{expediente.id}").json()
    assert [s["id"] for s in propio["subprocesos"]] == [str(primero)]
    assert {(a["accion"], a["subproceso_id"]) for a in propio["acciones_disponibles"]} == {
        ("SUBSANAR", str(primero))
    }
    filas_estudiante = cliente_de(personas.estudiante).get("/api/v1/expedientes").json()
    assert [f["subproceso_id"] for f in filas_estudiante["resultados"]] == [str(primero)]
