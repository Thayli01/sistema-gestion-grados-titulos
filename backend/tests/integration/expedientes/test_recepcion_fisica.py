"""Recepción física por Mesa de Partes (T046; FR-006a, FR-006b; research R5), con el
procedimiento de prueba inscrito: su regla de plazo de E_REVISION cuenta desde la recepción."""

from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.expedientes.aplicacion.casos_uso import EnviarExpediente
from modulos.expedientes.aplicacion.puertos import ExpedienteDatos
from modulos.expedientes.infraestructura.modelos import (
    Documento,
    Etapa,
    Expediente,
    RecepcionFisica,
)

from .conftest import Personas
from .utiles import actor, adjuntar_requisitos, caso, cliente_de, recibir

LIMA = ZoneInfo("America/Lima")
# Martes 1 de diciembre de 2026, 10:00 en Lima; no hay días no laborables registrados.
FECHA_OFICIAL = datetime(2026, 12, 1, 10, 0, tzinfo=LIMA)

pytestmark = pytest.mark.django_db


@pytest.fixture
def pendiente(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> ExpedienteDatos:
    expediente = crear_expediente()
    adjuntar_requisitos(expediente.id, personas.estudiante)
    caso(EnviarExpediente).ejecutar(actor(personas.estudiante), expediente.id)
    return expediente


def test_solo_mesa_de_partes_registra_la_recepcion(
    pendiente: ExpedienteDatos, personas: Personas
) -> None:
    for usuario in (personas.personal, personas.director, personas.estudiante):
        respuesta = recibir(cliente_de(usuario), pendiente.id, "OF-100", FECHA_OFICIAL)
        assert respuesta.status_code == 403
        assert respuesta.json()["codigo"] == "ACCESO_DENEGADO"
    assert not RecepcionFisica.objects.exists()
    respuesta = recibir(cliente_de(personas.mesa), pendiente.id, "OF-100", FECHA_OFICIAL)
    assert respuesta.status_code == 201, respuesta.content
    assert respuesta.json()["estado"] == "EN_REVISION"
    assert respuesta.json()["numero_expediente_oficial"] == "OF-100"


def test_sin_recepcion_el_expediente_no_avanza(
    pendiente: ExpedienteDatos, personas: Personas
) -> None:
    respuesta = cliente_de(personas.director).post(
        f"/api/v1/expedientes/{pendiente.id}/transiciones", {"accion": "DERIVAR"}, format="json"
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "TRANSICION_NO_PERMITIDA"
    assert Expediente.objects.get(pk=pendiente.id).estado == "PENDIENTE_RECEPCION"


def test_el_plazo_se_cuenta_desde_la_fecha_oficial_y_no_desde_la_carga(
    pendiente: ExpedienteDatos, personas: Personas
) -> None:
    carga = Documento.objects.filter(expediente_id=pendiente.id).order_by("subido_en").first()
    assert carga is not None and carga.subido_en > FECHA_OFICIAL + timedelta(days=1)
    recibir(cliente_de(personas.mesa), pendiente.id, "OF-101", FECHA_OFICIAL)
    etapa = Etapa.objects.get(expediente_id=pendiente.id, codigo="E_REVISION")
    assert etapa.inicio == FECHA_OFICIAL
    # 5 días hábiles posteriores (el día del evento no cuenta): 2, 3, 4, 7 y 8 de diciembre.
    assert etapa.vence == datetime(2026, 12, 8, 23, 59, 59, tzinfo=LIMA)
    recepcion = RecepcionFisica.objects.get(expediente_id=pendiente.id)
    assert recepcion.anio == 2026 and recepcion.fecha_oficial == FECHA_OFICIAL


def test_el_tramite_lo_indica_la_definicion_del_estado_pendiente(
    pendiente: ExpedienteDatos, personas: Personas
) -> None:
    respuesta = recibir(cliente_de(personas.mesa), pendiente.id, "OF-102", FECHA_OFICIAL,
                        tramite="OTRO_TRAMITE_ENVIADO")
    assert respuesta.status_code == 201
    assert RecepcionFisica.objects.get(expediente_id=pendiente.id).tramite == "TRAMITE_PRUEBA"
    assert respuesta.json()["recepciones"][0]["tramite"] == "TRAMITE_PRUEBA"


def test_numero_oficial_unico_por_anio_y_fecha_no_futura(
    pendiente: ExpedienteDatos, crear_expediente: Callable[..., ExpedienteDatos],
    personas: Personas,
) -> None:
    mesa = cliente_de(personas.mesa)
    futura = recibir(mesa, pendiente.id, "OF-103", datetime.now(LIMA) + timedelta(hours=1))
    assert futura.status_code == 400 and futura.json()["codigo"] == "FECHA_OFICIAL_FUTURA"
    assert recibir(mesa, pendiente.id, "OF-103", FECHA_OFICIAL).status_code == 201

    otro = crear_expediente()
    adjuntar_requisitos(otro.id, personas.estudiante)
    caso(EnviarExpediente).ejecutar(actor(personas.estudiante), otro.id)
    duplicada = recibir(mesa, otro.id, "OF-103", FECHA_OFICIAL + timedelta(days=2))
    assert duplicada.status_code == 409 and duplicada.json()["codigo"] == "RECEPCION_DUPLICADA"
    assert Expediente.objects.get(pk=otro.id).estado == "PENDIENTE_RECEPCION"
    # El mismo número en otro año (hora de Lima) sí se admite.
    anterior = recibir(mesa, otro.id, "OF-103", datetime(2025, 12, 31, 23, 0, tzinfo=LIMA))
    assert anterior.status_code == 201


def test_un_estado_no_pendiente_no_admite_recepcion(
    crear_expediente: Callable[..., ExpedienteDatos], personas: Personas
) -> None:
    borrador = crear_expediente()
    respuesta = recibir(cliente_de(personas.mesa), borrador.id, "OF-104", FECHA_OFICIAL)
    assert respuesta.status_code == 409 and respuesta.json()["codigo"] == "TRANSICION_NO_PERMITIDA"


def test_mesa_de_partes_fuera_de_su_facultad(
    pendiente: ExpedienteDatos, crear_usuario: Callable[..., object], otra_escuela: object,
) -> None:
    from modulos.identidad.infraestructura.modelos import Rol

    ajena = crear_usuario({"rol": Rol.MESA_PARTES, "facultad": otra_escuela.facultad})  # type: ignore[attr-defined]
    respuesta = recibir(cliente_de(ajena), pendiente.id, "OF-105", FECHA_OFICIAL)  # type: ignore[arg-type]
    assert respuesta.status_code == 403
    assert RegistroAuditoria.objects.filter(
        accion="ACCESO_DENEGADO", expediente_id=pendiente.id, rol_activo="MESA_PARTES"
    ).exists()


def test_pendientes_de_recepcion(pendiente: ExpedienteDatos, personas: Personas) -> None:
    mesa = cliente_de(personas.mesa)
    filas = mesa.get("/api/v1/mesa-partes/pendientes").json()
    assert [f["id"] for f in filas] == [str(pendiente.id)]
    assert filas[0]["subproceso_id"] is None and filas[0]["etapa_actual"] == "E_RECEPCION"
    recibir(mesa, pendiente.id, "OF-106", FECHA_OFICIAL)
    assert mesa.get("/api/v1/mesa-partes/pendientes").json() == []
    assert cliente_de(personas.personal).get("/api/v1/mesa-partes/pendientes").status_code == 403


def test_la_recepcion_queda_en_la_auditoria_con_el_rol_activo(
    pendiente: ExpedienteDatos, personas: Personas
) -> None:
    recibir(cliente_de(personas.mesa), pendiente.id, "OF-107", FECHA_OFICIAL)
    registro = RegistroAuditoria.objects.get(
        accion="RECEPCION_REGISTRADA", expediente_id=pendiente.id
    )
    assert registro.rol_activo == "MESA_PARTES" and registro.usuario_id == personas.mesa.pk
    assert registro.resumen["tramite"] == "TRAMITE_PRUEBA"
    assert registro.resumen["estado"] == {"antes": "PENDIENTE_RECEPCION", "despues": "EN_REVISION"}
