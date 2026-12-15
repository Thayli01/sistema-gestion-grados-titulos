"""Reglas del núcleo aprobadas el 2026-12-12 (T181; research R2, R4, R5, R8; data-model §3),
con el procedimiento de prueba inscrito."""

import json
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from django.db import IntegrityError, transaction

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.expedientes.aplicacion.casos_uso import (
    AbrirSubproceso,
    EjecutarTransicion,
    LevantarObservacion,
)
from modulos.expedientes.aplicacion.puertos import (
    ContextoDecision,
    ContextoEfecto,
    EfectoInscrito,
    ExpedienteDatos,
)
from modulos.expedientes.aplicacion.registro import REGISTRO
from modulos.expedientes.infraestructura.modelos import (
    Decision,
    Documento,
    Etapa,
    Expediente,
    Observacion,
    Subproceso,
)
from tests.apoyo_expedientes import (
    PROC_SIMPLE,
    PROC_SUB,
    definicion_con_subprocesos,
    definicion_simple,
)

from .conftest import CanalEnMemoria, Personas
from .utiles import (
    actor,
    adjuntar,
    caso,
    cliente_de,
    emitir,
    llevar_a_comision,
    llevar_a_revision,
)

FECHA = datetime(2026, 12, 1, 10, tzinfo=ZoneInfo("America/Lima"))
pytestmark = pytest.mark.django_db


def estado(expediente: ExpedienteDatos) -> Expediente:
    return Expediente.objects.get(pk=expediente.id)


# --- Efectos posteriores -------------------------------------------------------------------------


class AbrirFaseB:
    """Efecto de prueba: concluye la fase actual, abre FASE_B y cambia el estado general. Cada
    operación se repite para comprobar que el núcleo no duplica lo que ya existe."""

    def __init__(self, falla: bool = False) -> None:
        self.falla, self.llamadas = falla, 0

    def aplicar(self, contexto: ContextoEfecto) -> None:
        self.llamadas += 1
        for _ in range(2):
            contexto.abrir_subproceso("FASE_B")
            assert contexto.subproceso_id is not None
            contexto.concluir_subproceso(contexto.subproceso_id)
            contexto.cambiar_estado_general("EN_FASE_B")
        if self.falla:
            raise RuntimeError("Falla simulada del efecto posterior")


@pytest.fixture
def con_efecto(registro_prueba: Any) -> Iterator[Callable[[bool], AbrirFaseB]]:
    with REGISTRO.aislado() as registro:
        def inscribir(falla: bool) -> AbrirFaseB:
            efecto = AbrirFaseB(falla)
            registro.inscribir_definicion(definicion_simple())
            registro.inscribir_definicion(
                definicion_con_subprocesos(efectos=(EfectoInscrito("FASE_A", "DERIVAR", efecto),))
            )
            return efecto

        yield inscribir


def _fase_a_en_revision(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> tuple[ExpedienteDatos, UUID]:
    expediente = crear_expediente(PROC_SUB, personas.estudiante)
    fase_a = caso(AbrirSubproceso).ejecutar(actor(personas.director), expediente.id, "FASE_A")
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA,
                      subproceso_id=fase_a)
    return expediente, fase_a


def test_efecto_posterior_en_la_misma_transaccion_e_idempotente(
    con_efecto: Callable[[bool], AbrirFaseB], crear_expediente: Callable[..., ExpedienteDatos],
    personas: Personas,
) -> None:
    efecto = con_efecto(False)
    expediente, fase_a = _fase_a_en_revision(crear_expediente, personas)
    respuesta = cliente_de(personas.director).post(
        f"/api/v1/expedientes/{expediente.id}/transiciones", {"accion": "DERIVAR"}, format="json"
    )
    assert respuesta.status_code == 200, respuesta.content
    assert efecto.llamadas == 1
    subprocesos = {s.tipo: s for s in Subproceso.objects.filter(expediente_id=expediente.id)}
    assert set(subprocesos) == {"FASE_A", "FASE_B"}
    assert subprocesos["FASE_A"].concluido_en is not None
    assert subprocesos["FASE_A"].estado == "EN_COMISION"
    assert Etapa.objects.get(subproceso_id=fase_a, codigo="E_COMISION").estado == "ANULADA"
    assert subprocesos["FASE_B"].estado == "BORRADOR" and subprocesos["FASE_B"].concluido_en is None
    assert estado(expediente).estado == "EN_FASE_B"
    assert estado(expediente).subproceso_actual == "FASE_B"
    acciones = list(RegistroAuditoria.objects.filter(expediente_id=expediente.id)
                    .values_list("accion", flat=True))
    for accion in ("TRANSICION", "SUBPROCESO_CONCLUIDO", "ESTADO_GENERAL_CAMBIADO"):
        assert acciones.count(accion) == 1
    assert acciones.count("SUBPROCESO_ABIERTO") == 2  # FASE_A al inicio y FASE_B una sola vez


def test_si_el_efecto_falla_no_se_guarda_la_transicion(
    con_efecto: Callable[[bool], AbrirFaseB], crear_expediente: Callable[..., ExpedienteDatos],
    personas: Personas,
) -> None:
    con_efecto(True)
    expediente, fase_a = _fase_a_en_revision(crear_expediente, personas)
    antes = RegistroAuditoria.objects.filter(expediente_id=expediente.id).count()
    with pytest.raises(RuntimeError):
        caso(EjecutarTransicion).ejecutar(actor(personas.director), expediente.id, "DERIVAR")
    assert Subproceso.objects.get(pk=fase_a).estado == "EN_REVISION"
    assert not Subproceso.objects.filter(expediente_id=expediente.id, tipo="FASE_B").exists()
    assert estado(expediente).estado == "EN_FASE_A"
    assert not Etapa.objects.filter(expediente_id=expediente.id, codigo="E_COMISION").exists()
    assert RegistroAuditoria.objects.filter(expediente_id=expediente.id).count() == antes


# --- Versiones de requisitos ---------------------------------------------------------------------


def test_un_requisito_cargado_dos_veces_deja_dos_versiones(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    estudiante = cliente_de(personas.estudiante)
    primera = adjuntar(estudiante, expediente.id, tipo_requisito="REQ_SOLICITUD").json()
    segunda = adjuntar(estudiante, expediente.id, tipo_requisito="REQ_SOLICITUD").json()
    anterior = Documento.objects.get(pk=primera["id"])
    assert str(anterior.reemplazado_por_id) == segunda["id"] and anterior.archivo
    detalle = estudiante.get(f"/api/v1/expedientes/{expediente.id}").json()
    requisito = next(r for r in detalle["requisitos"] if r["codigo"] == "REQ_SOLICITUD")
    assert requisito["cumplido"] and requisito["documento"]["id"] == segunda["id"]
    versiones = {
        d["id"]: d for d in detalle["documentos"] if d["tipo_requisito"] == "REQ_SOLICITUD"
    }
    assert versiones[primera["id"]]["vigente"] is False
    assert versiones[primera["id"]]["reemplazado_por_id"] == segunda["id"]
    assert versiones[segunda["id"]]["vigente"] is True
    # La base rechaza una segunda versión vigente (los nulos de subproceso cuentan como iguales).
    with pytest.raises(IntegrityError), transaction.atomic():
        Documento.objects.create(
            expediente_id=expediente.id, clase="REQUISITO",
            tipo_requisito_id=anterior.tipo_requisito_id, subido_por=personas.estudiante,
        )


def test_un_requisito_solo_se_carga_antes_de_enviar_o_al_subsanar(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA)
    estudiante = cliente_de(personas.estudiante)
    tarde = adjuntar(estudiante, expediente.id, tipo_requisito="REQ_SOLICITUD")
    assert tarde.status_code == 409 and tarde.json()["codigo"] == "TRANSICION_NO_PERMITIDA"
    cliente_de(personas.director).post(f"/api/v1/expedientes/{expediente.id}/observaciones",
                                       {"observaciones": ["Reemplace la solicitud"]},
                                       format="json")
    assert adjuntar(estudiante, expediente.id, tipo_requisito="REQ_SOLICITUD").status_code == 201


# --- Observaciones y subsanación -----------------------------------------------------------------


def test_subsanacion_con_observaciones_pendientes_y_rondas(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA)
    base = f"/api/v1/expedientes/{expediente.id}"
    director, estudiante = cliente_de(personas.director), cliente_de(personas.estudiante)
    creadas = director.post(f"{base}/observaciones",
                            {"observaciones": ["Falta firma", "Corrija la fecha"]},
                            format="json").json()
    assert [o["ronda"] for o in creadas] == [1, 1] and creadas[0]["plazo_levantamiento"]
    etapa = Etapa.objects.get(expediente_id=expediente.id, codigo="E_REVISION")
    assert etapa.estado == "OBSERVADA"

    subsanar = {"accion": "SUBSANAR"}
    pendiente = estudiante.post(f"{base}/transiciones", subsanar, format="json")
    assert pendiente.status_code == 409 and pendiente.json()["codigo"] == "OBSERVACIONES_PENDIENTES"
    estudiante.post(f"/api/v1/observaciones/{creadas[0]['id']}/levantar",
                    {"comentario": "Firmado"}, format="json")
    assert estudiante.post(f"{base}/transiciones", subsanar, format="json").status_code == 409
    levantada = estudiante.post(f"/api/v1/observaciones/{creadas[1]['id']}/levantar", {},
                                format="json")
    assert levantada.status_code == 200 and levantada.json()["estado"] == "LEVANTADA"
    otra_vez = estudiante.post(f"/api/v1/observaciones/{creadas[1]['id']}/levantar", {},
                               format="json")
    assert otra_vez.status_code == 409 and otra_vez.json()["codigo"] == "OBSERVACION_YA_LEVANTADA"
    assert estudiante.post(f"{base}/transiciones", subsanar, format="json").status_code == 200
    etapa.refresh_from_db()
    assert etapa.estado == "EN_CURSO" and estado(expediente).estado == "EN_REVISION"
    # La misma etapa se mantiene (no se crea otra) y su plazo no se reinicia (no se declaró).
    assert Etapa.objects.filter(expediente_id=expediente.id, codigo="E_REVISION").count() == 1

    segunda = director.post(f"{base}/observaciones", {"observaciones": ["Otra"]}, format="json")
    assert segunda.json()[0]["ronda"] == 2
    caso(LevantarObservacion).ejecutar(actor(personas.estudiante), UUID(segunda.json()[0]["id"]))
    estudiante.post(f"{base}/transiciones", subsanar, format="json")
    tercera = director.post(f"{base}/observaciones", {"observaciones": ["Tercera"]}, format="json")
    assert tercera.status_code == 409 and tercera.json()["codigo"] == "MAXIMO_RONDAS_OBSERVACION"
    assert Observacion.objects.filter(etapa=etapa).count() == 3


# --- Cierre y decisiones -------------------------------------------------------------------------


def test_cerrado_en_solo_en_un_estado_final(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_comision(expediente.id, personas.estudiante, personas.mesa, personas.director, FECHA)
    assert estado(expediente).cerrado_en is None
    comision = cliente_de(personas.comision)
    documento = emitir(comision, expediente.id)
    respuesta = comision.post(
        f"/api/v1/expedientes/{expediente.id}/decisiones",
        {"tipo": "DICTAMEN_PRUEBA", "resultado": "FAVORABLE", "documento_id": documento},
        format="json",
    )
    assert respuesta.status_code == 201, respuesta.content
    final = estado(expediente)
    assert final.estado == "APROBADO" and final.cerrado_en is not None
    assert final.etapa_actual_id is None
    assert Etapa.objects.get(expediente_id=expediente.id, codigo="E_COMISION").estado == (
        "COMPLETADA"
    )
    decision = Decision.objects.get(expediente_id=expediente.id)
    assert decision.rol_activo == "COMISION_DICTAMINADORA" and decision.resultado == "FAVORABLE"


def test_personal_administrativo_registra_solo_los_tipos_que_se_le_admiten(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_comision(expediente.id, personas.estudiante, personas.mesa, personas.director, FECHA)
    personal = cliente_de(personas.personal)
    documento = emitir(personal, expediente.id, "ACTO_ADMINISTRATIVO", "ACTO-01-2026")
    base = f"/api/v1/expedientes/{expediente.id}/decisiones"
    no_admitido = personal.post(base, {"tipo": "DICTAMEN_PRUEBA", "resultado": "FAVORABLE",
                                       "documento_id": documento}, format="json")
    assert no_admitido.status_code == 403
    admitido = personal.post(base, {"tipo": "ACTO_PRUEBA", "resultado": "FAVORABLE",
                                    "documento_id": documento}, format="json")
    assert admitido.status_code == 201, admitido.content
    assert estado(expediente).estado == "EN_ACTO" and estado(expediente).cerrado_en is None
    assert Decision.objects.get(expediente_id=expediente.id).rol_activo == "PERSONAL_ADMINISTRATIVO"
    assert RegistroAuditoria.objects.get(
        accion="DECISION_REGISTRADA", expediente_id=expediente.id
    ).rol_activo == "PERSONAL_ADMINISTRATIVO"
    # Sin documento emitido con número y fecha, la decisión no se registra.
    requisito = Documento.objects.filter(expediente_id=expediente.id, clase="REQUISITO").first()
    assert requisito is not None
    invalido = cliente_de(personas.decano).post(
        base, {"tipo": "CIERRE_PRUEBA", "resultado": "FAVORABLE",
               "documento_id": str(requisito.id)}, format="json")
    assert invalido.status_code == 400
    assert invalido.json()["codigo"] == "DOCUMENTO_DECISION_INVALIDO"


class ManejadorPrueba:
    campos_adicionales = frozenset({"solicitud_prueba_id"})

    def __init__(self) -> None:
        self.aplicados: list[tuple[UUID, Mapping[str, Any]]] = []

    def validar(self, contexto: ContextoDecision, campos: Mapping[str, Any]) -> None:
        from modulos.compartido.dominio.errores import ReglaNegocioViolada

        if "solicitud_prueba_id" not in campos:
            raise ReglaNegocioViolada("Falta la solicitud.", codigo="SOLICITUD_CAMBIO_REQUERIDA")

    def aplicar(self, contexto: ContextoDecision, decision_id: UUID,
                campos: Mapping[str, Any]) -> None:
        self.aplicados.append((decision_id, dict(campos)))


def test_manejador_de_decision_y_decision_duplicada(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas,
    registro_prueba: Any,
) -> None:
    manejador = ManejadorPrueba()
    registro_prueba.inscribir_manejador(PROC_SIMPLE, "CAMBIO_PRUEBA", manejador)
    expediente = crear_expediente()
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA)
    director = cliente_de(personas.director)
    documento = emitir(director, expediente.id, "RESOLUCION", "RES-07-2026")
    base = f"/api/v1/expedientes/{expediente.id}/decisiones"
    datos = {"tipo": "CAMBIO_PRUEBA", "resultado": "FAVORABLE", "documento_id": documento}
    falta = director.post(base, datos, format="json")
    assert falta.status_code == 400 and falta.json()["codigo"] == "SOLICITUD_CAMBIO_REQUERIDA"
    ajeno = director.post(base, {**datos, "solicitud_cambio_id": str(expediente.id)},
                          format="json")
    assert ajeno.status_code == 400 and ajeno.json()["codigo"] == "CAMPO_NO_ADMITIDO"
    datos["solicitud_prueba_id"] = "SOL-1"
    assert director.post(base, datos, format="json").status_code == 201
    assert len(manejador.aplicados) == 1 and manejador.aplicados[0][1] == {
        "solicitud_prueba_id": "SOL-1"
    }
    assert estado(expediente).estado == "EN_REVISION"  # el tipo no produce transición
    duplicada = director.post(base, datos, format="json")
    assert duplicada.status_code == 409 and duplicada.json()["codigo"] == "DECISION_DUPLICADA"
    assert Decision.objects.filter(expediente_id=expediente.id).count() == 1


# --- Participantes -------------------------------------------------------------------------------


class Participantes:
    def __init__(self, asesor: UUID, expediente: UUID) -> None:
        self.asesor, self.expediente = asesor, expediente

    def participantes(self, expediente_id: UUID, rol: str) -> frozenset[UUID]:
        designado = rol == "ASESOR" and expediente_id == self.expediente
        return frozenset({self.asesor}) if designado else frozenset()

    def expedientes_de(self, usuario_id: UUID, rol: str) -> frozenset[UUID]:
        designado = rol == "ASESOR" and usuario_id == self.asesor
        return frozenset({self.expediente}) if designado else frozenset()


def test_asesor_solo_ve_los_expedientes_de_participantes(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas, registro_prueba: Any,
) -> None:
    primero, segundo = crear_expediente(), crear_expediente()
    asesor = cliente_de(personas.asesor)
    assert asesor.get("/api/v1/expedientes").json() == {"total": 0, "resultados": []}
    assert asesor.get(f"/api/v1/expedientes/{primero.id}").status_code == 403
    registro_prueba.inscribir_participantes(PROC_SIMPLE, Participantes(personas.asesor.pk,
                                                                       primero.id))
    filas = asesor.get("/api/v1/expedientes").json()["resultados"]
    assert [f["id"] for f in filas] == [str(primero.id)]
    assert asesor.get(f"/api/v1/expedientes/{primero.id}").status_code == 200
    assert asesor.get(f"/api/v1/expedientes/{segundo.id}").status_code == 403


# --- Historial visible y auditoría técnica -------------------------------------------------------


def test_historial_visible_del_estudiante_y_auditoria_tecnica(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_comision(expediente.id, personas.estudiante, personas.mesa, personas.director, FECHA)
    estudiante = cliente_de(personas.estudiante)
    documento = Documento.objects.filter(expediente_id=expediente.id).first()
    assert documento is not None
    assert estudiante.get(f"/api/v1/documentos/{documento.id}/archivo").status_code == 200
    denegado = estudiante.post(f"/api/v1/expedientes/{expediente.id}/transiciones",
                               {"accion": "DERIVAR"}, format="json")
    assert denegado.status_code == 409  # el estado ya no lo admite: no es un acceso denegado
    # Un acceso denegado por ámbito queda en la auditoría del expediente.
    assert cliente_de(personas.ajeno).get(f"/api/v1/expedientes/{expediente.id}").status_code == 403
    acciones = set(RegistroAuditoria.objects.filter(expediente_id=expediente.id)
                   .values_list("accion", flat=True))
    assert {"DOCUMENTO_DESCARGADO", "ACCESO_DENEGADO"} <= acciones

    historial = estudiante.get(f"/api/v1/expedientes/{expediente.id}/historial").json()
    eventos = [e["evento"] for e in historial]
    assert eventos[0] == "EXPEDIENTE_CREADO"
    assert {"EXPEDIENTE_ENVIADO", "RECEPCION_REGISTRADA", "TRANSICION"} <= set(eventos)
    assert not {"DOCUMENTO_DESCARGADO", "ACCESO_DENEGADO"} & set(eventos)
    assert all("resumen" not in e for e in historial)
    propios = [e for e in historial if e["evento"] == "EXPEDIENTE_ENVIADO"]
    assert propios[0]["actor"] == personas.estudiante.get_full_name()
    de_otros = [e for e in historial if e["rol_activo"] in ("MESA_PARTES", "DIRECTOR_ESCUELA")]
    assert de_otros and all(e["actor"] is None for e in de_otros)
    transicion = next(e for e in historial if e["evento"] == "TRANSICION")
    assert "EN_REVISION" in transicion["descripcion"] and transicion["etapa"] == "E_REVISION"

    director = cliente_de(personas.director).get(f"/api/v1/expedientes/{expediente.id}/historial")
    assert any(e["actor"] == personas.director.get_full_name() for e in director.json())

    ruta = f"/api/v1/expedientes/{expediente.id}/auditoria"
    for usuario in (personas.estudiante, personas.director):
        respuesta = cliente_de(usuario).get(ruta)
        assert respuesta.status_code == 403 and respuesta.json()["codigo"] == "ACCESO_DENEGADO"
    tecnica = cliente_de(personas.administrador).get(ruta)
    assert tecnica.status_code == 200
    assert {"DOCUMENTO_DESCARGADO", "ACCESO_DENEGADO"} <= {r["accion"] for r in tecnica.json()}
    assert all("resumen" in r for r in tecnica.json())


# --- Detalle, notificaciones y auditoría ---------------------------------------------------------


def test_detalle_lista_documentos_recibidos_y_emitidos(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_comision(expediente.id, personas.estudiante, personas.mesa, personas.director, FECHA)
    emitir(cliente_de(personas.comision), expediente.id)
    detalle = cliente_de(personas.director).get(f"/api/v1/expedientes/{expediente.id}").json()
    assert {d["clase"] for d in detalle["documentos"]} == {
        "REQUISITO", "CONSTANCIA_RECEPCION", "DICTAMEN"
    }
    assert detalle["estado"] == "EN_COMISION" and detalle["etapa_actual"] == "E_COMISION"
    assert detalle["vence"] is not None and detalle["vencida"] is False
    assert [e["codigo"] for e in detalle["etapas"]] == [
        "E_PRESENTACION", "E_RECEPCION", "E_REVISION", "E_COMISION"
    ]
    assert [e["estado"] for e in detalle["etapas"]][:3] == ["COMPLETADA"] * 3
    assert len(detalle["avisos_normativos"]) == 5  # los que aplican al procedimiento BACHILLER


def test_notificaciones_de_observacion_y_decision_por_el_puerto(
    canal: CanalEnMemoria, crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA)
    cliente_de(personas.director).post(f"/api/v1/expedientes/{expediente.id}/observaciones",
                                       {"observaciones": ["Falta firma"]}, format="json")
    assert [(n.tipo, n.destinatario_id) for n in canal.enviadas if n.tipo != "ETAPA_ASIGNADA"] == [
        ("OBSERVACION", personas.estudiante.pk)
    ]
    # FR-024: al recibir Mesa de Partes el expediente, la etapa llega al Director (responsable
    # por rol en su escuela) y se informa al estudiante.
    asignadas = {n.destinatario_id for n in canal.enviadas if n.tipo == "ETAPA_ASIGNADA"}
    assert {personas.director.pk, personas.estudiante.pk} <= asignadas
    canal.enviadas.clear()
    comision = cliente_de(personas.comision)
    documento = emitir(comision, expediente.id)
    rechazada = comision.post(f"/api/v1/expedientes/{expediente.id}/decisiones",
                              {"tipo": "DICTAMEN_PRUEBA", "resultado": "FAVORABLE",
                               "documento_id": documento}, format="json")
    assert rechazada.status_code == 409 and canal.enviadas == []  # revertida: no notifica
    caso(LevantarObservacion).ejecutar(
        actor(personas.estudiante),
        Observacion.objects.get(etapa__expediente_id=expediente.id).id,
    )
    caso(EjecutarTransicion).ejecutar(actor(personas.estudiante), expediente.id, "SUBSANAR")
    caso(EjecutarTransicion).ejecutar(actor(personas.director), expediente.id, "DERIVAR")
    aceptada = comision.post(f"/api/v1/expedientes/{expediente.id}/decisiones",
                             {"tipo": "DICTAMEN_PRUEBA", "resultado": "DESFAVORABLE",
                              "documento_id": documento}, format="json")
    assert aceptada.status_code == 201
    assert estado(expediente).estado == "DENEGADO" and estado(expediente).cerrado_en
    assert [(n.tipo, n.destinatario_id) for n in canal.enviadas if n.tipo == "DECISION"] == [
        ("DECISION", personas.estudiante.pk)
    ]


def test_la_auditoria_guarda_el_rol_activo_y_ninguna_ip(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    expediente = crear_expediente()
    cliente = cliente_de(personas.estudiante)
    respuesta = cliente.post(
        f"/api/v1/expedientes/{expediente.id}/documentos",
        {"clase": "REQUISITO", "tipo_requisito": "REQ_OPCIONAL", "datos": json.dumps({"n": 1})},
        format="multipart", REMOTE_ADDR="203.0.113.77", HTTP_X_FORWARDED_FOR="198.51.100.23",
    )
    assert respuesta.status_code == 201, respuesta.content
    campos = {f.name for f in RegistroAuditoria._meta.get_fields()}
    assert not {c for c in campos if "ip" in c.split("_")}
    registros = list(RegistroAuditoria.objects.filter(expediente_id=expediente.id))
    assert registros and all(r.rol_activo for r in registros)
    volcado = json.dumps([r.resumen for r in registros])
    assert "203.0.113.77" not in volcado and "198.51.100.23" not in volcado
    adjunto = next(r for r in registros if r.accion == "DOCUMENTO_ADJUNTADO")
    assert adjunto.rol_activo == "ESTUDIANTE" and adjunto.usuario_id == personas.estudiante.pk


def test_el_comentario_de_la_transicion_se_acepta_y_no_se_almacena(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    """Contrato, POST /expedientes/{id}/transiciones: `comentario` es opcional y no se guarda; la
    transición queda auditada con acción, estados, etapa, usuario, rol activo y fecha."""
    expediente = crear_expediente()
    llevar_a_revision(expediente.id, personas.estudiante, personas.mesa, FECHA)
    texto = "Comentario ficticio de la directora"
    respuesta = cliente_de(personas.director).post(
        f"/api/v1/expedientes/{expediente.id}/transiciones",
        {"accion": "DERIVAR", "comentario": texto}, format="json",
    )
    assert respuesta.status_code == 200, respuesta.content
    (registro,) = RegistroAuditoria.objects.filter(
        expediente_id=expediente.id, accion="TRANSICION"
    )
    assert registro.resumen == {
        "accion": "DERIVAR", "estado": {"antes": "EN_REVISION", "despues": "EN_COMISION"},
        "etapa": "E_REVISION", "subproceso_id": None,
    }
    assert registro.usuario_id == personas.director.pk
    assert registro.rol_activo == "DIRECTOR_ESCUELA" and registro.fecha_hora is not None
    assert texto not in json.dumps([r.resumen for r in RegistroAuditoria.objects.all()])
    largo = cliente_de(personas.director).post(
        f"/api/v1/expedientes/{expediente.id}/transiciones",
        {"accion": "DERIVAR", "comentario": "x" * 2001}, format="json",
    )
    assert largo.status_code == 400
