"""`revisar_plazos` contra PostgreSQL (T113, T114, T115; research R7).

Registra alertas POR_VENCER y VENCIDO y notifica al responsable por rol, al estudiante y, si la
etapa es del jurado, al Decano (Art. 27); repetirla no duplica nada; **no cambia ningún estado**;
una ejecución simultánea termina OMITIDA_EN_CURSO; la última ejecución se consulta por la API.
"""

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.core.management import call_command
from django.db import connections
from rest_framework.test import APIClient

from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.compartido.infraestructura.modelos import EjecucionTarea
from modulos.compartido.infraestructura.reloj import RelojFijable
from modulos.compartido.infraestructura.tareas import CLAVES
from modulos.expedientes.infraestructura.modelos import (
    Etapa,
    Expediente,
    IntegranteExpediente,
)
from modulos.identidad.infraestructura.modelos import AsignacionRol, Estudiante, Rol, Usuario
from modulos.notificaciones.infraestructura.modelos import Notificacion
from modulos.plazos.infraestructura.modelos import AlertaPlazo

pytestmark = pytest.mark.django_db
LIMA = ZoneInfo("America/Lima")
AHORA = datetime(2026, 12, 14, 10, tzinfo=LIMA)  # lunes
CLAVE = "Clave-de-prueba-123"


@pytest.fixture(autouse=True)
def reloj_fijo(monkeypatch: pytest.MonkeyPatch) -> None:
    reloj = RelojFijable(lambda: AHORA)
    for ruta in (
        "modulos.plazos.infraestructura.tarea",
        "modulos.compartido.infraestructura.tareas",
    ):
        monkeypatch.setattr(f"{ruta}.obtener_reloj", lambda: reloj)


def usuario(dni: str, rol: str, **ambito: Any) -> Usuario:
    u = Usuario.objects.create_user(dni=dni, correo=f"{dni}@ejemplo.test", password=CLAVE,
                                    nombres="Ficticio", apellido_paterno="Prueba",
                                    apellido_materno="Demo")
    AsignacionRol.objects.create(usuario=u, rol=rol, **ambito)
    return u


@pytest.fixture
def datos(db: Any) -> dict[str, Any]:
    facultad = Facultad.objects.create(codigo="FT", nombre="Facultad Ficticia")
    otra = Facultad.objects.create(codigo="FO", nombre="Otra Facultad")
    escuela = EscuelaProfesional.objects.create(facultad=facultad, codigo="EPT", nombre="Escuela")
    estudiante = usuario("50000101", Rol.ESTUDIANTE, escuela=escuela)
    ficha = Estudiante.objects.create(usuario=estudiante, codigo="T-0101", escuela=escuela)
    personas = {
        "estudiante": estudiante,
        "comision": usuario("50000102", Rol.COMISION_DICTAMINADORA, facultad=facultad),
        "comision_otra": usuario("50000103", Rol.COMISION_DICTAMINADORA, facultad=otra),
        "decano": usuario("50000104", Rol.DECANO, facultad=facultad),
        "jurado": usuario("50000105", Rol.JURADO),
        "admin": usuario("50000106", Rol.ADMINISTRADOR),
    }
    expediente = Expediente.objects.create(
        codigo="BAC-2026-000101", procedimiento="BACHILLER", escuela=escuela, estado="EN_COMISION"
    )
    IntegranteExpediente.objects.create(expediente=expediente, estudiante=ficha, orden=1)

    def etapa(nombre: str, rol: str, vence: datetime | None, estado: str = "EN_CURSO",
              responsable: Usuario | None = None) -> Etapa:
        return Etapa.objects.create(
            expediente=expediente, codigo=nombre.upper(), nombre=nombre, rol_responsable=rol,
            responsable=responsable, estado=estado, inicio=AHORA - timedelta(days=10), vence=vence,
        )

    fin = datetime(2026, 12, 15, 23, 59, 59, tzinfo=LIMA)
    return {
        **personas, "expediente": expediente,
        "vencida": etapa("Comisión", Rol.COMISION_DICTAMINADORA, AHORA - timedelta(days=1)),
        "por_vencer": etapa("Comisión 2", Rol.COMISION_DICTAMINADORA, fin),
        "lejana": etapa("Comisión 3", Rol.COMISION_DICTAMINADORA, fin + timedelta(days=20)),
        "sin_vence": etapa("Dictamen del jurado", Rol.JURADO, None),  # aspecto 3
        "cerrada": etapa("Escuela", Rol.DIRECTOR_ESCUELA, AHORA - timedelta(days=5), "COMPLETADA"),
        "jurado_vencida": etapa("Revisión de tesis", Rol.JURADO, AHORA - timedelta(hours=2),
                                responsable=personas["jurado"]),
    }


def estados() -> list[tuple[str, str]]:
    return sorted(
        [(str(e.id), e.estado) for e in Etapa.objects.all()]
        + [(str(x.id), x.estado) for x in Expediente.objects.all()]
    )


def destinatarios(etapa: Etapa) -> set[str]:
    return {
        n.destinatario.dni for n in Notificacion.objects.filter(etapa=etapa).select_related(
            "destinatario")
    }


def test_registra_alertas_notifica_y_no_cambia_estados(datos: dict[str, Any]) -> None:
    antes = estados()
    call_command("revisar_plazos")
    assert estados() == antes  # Prueba obligatoria (R13): ningún estado cambia.

    alertas = {(a.etapa_id, a.tipo) for a in AlertaPlazo.objects.all()}
    assert alertas == {
        (datos["vencida"].id, "VENCIDO"), (datos["por_vencer"].id, "POR_VENCER"),
        (datos["jurado_vencida"].id, "VENCIDO"),
    }
    # Responsable por rol en el ámbito (no la Comisión de otra facultad) y el estudiante.
    assert destinatarios(datos["vencida"]) == {"50000102", "50000101"}
    # Etapa del jurado: el miembro designado, el estudiante y el Decano (Art. 27).
    assert destinatarios(datos["jurado_vencida"]) == {"50000105", "50000101", "50000104"}
    assert Notificacion.objects.filter(tipo="VENCIDO", alerta__isnull=False).count() == 5

    call_command("revisar_plazos")  # idempotente
    assert AlertaPlazo.objects.count() == 3 and Notificacion.objects.count() == 7
    assert estados() == antes
    ejecuciones = list(EjecucionTarea.objects.order_by("inicio", "estado"))
    assert [e.estado for e in ejecuciones] == ["EXITOSA", "EXITOSA"]
    assert sorted(e.alertas_registradas or 0 for e in ejecuciones) == [0, 3]


def test_ejecucion_simultanea_se_omite(datos: dict[str, Any]) -> None:
    otra = connections.create_connection("default")
    try:
        with otra.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", [CLAVES["REVISAR_PLAZOS"]])
        call_command("revisar_plazos")
        assert EjecucionTarea.objects.get().estado == "OMITIDA_EN_CURSO"
        assert AlertaPlazo.objects.count() == 0
    finally:
        otra.close()
    call_command("revisar_plazos")
    assert AlertaPlazo.objects.count() == 3


def test_bandeja_de_notificaciones_y_ultima_ejecucion(datos: dict[str, Any]) -> None:
    call_command("revisar_plazos")
    estudiante = APIClient()
    assert estudiante.post("/api/v1/auth/login", {"usuario": "50000101", "clave": CLAVE},
                           format="json").status_code == 200
    propias = estudiante.get("/api/v1/notificaciones").json()
    assert {n["tipo"] for n in propias} == {"VENCIDO", "POR_VENCER"} and len(propias) == 3
    assert all(n["expediente_id"] == str(datos["expediente"].id) for n in propias)
    leida = propias[0]["id"]
    assert estudiante.post(f"/api/v1/notificaciones/{leida}/leer").status_code == 204
    assert len(estudiante.get("/api/v1/notificaciones", {"no_leidas": "true"}).json()) == 2

    # Nadie lee ni marca las notificaciones de otro.
    comision = APIClient()
    comision.post("/api/v1/auth/login", {"usuario": "50000102", "clave": CLAVE}, format="json")
    assert leida not in {n["id"] for n in comision.get("/api/v1/notificaciones").json()}
    assert comision.post(f"/api/v1/notificaciones/{leida}/leer").status_code == 404

    detalle = comision.get(f"/api/v1/expedientes/{datos['expediente'].id}").json()
    assert {a["tipo"] for a in detalle["alertas_plazo"]} == {"VENCIDO", "POR_VENCER"}

    assert comision.get("/api/v1/admin/tareas/revisar-plazos/ultima-ejecucion").status_code == 403
    admin = APIClient()
    admin.post("/api/v1/auth/login", {"usuario": "50000106", "clave": CLAVE}, format="json")
    ultima = admin.get("/api/v1/admin/tareas/revisar-plazos/ultima-ejecucion").json()
    assert ultima["ultima_exitosa"]["estado"] == "EXITOSA"
    assert ultima["ultima"]["alertas_registradas"] == 3


def test_bandeja_muestra_la_alerta_registrada_de_la_etapa(datos: dict[str, Any]) -> None:
    """T123: la fila de la bandeja lleva la alerta de su etapa actual (POR_VENCER o VENCIDO);
    las detectadas después de `ahora` (fecha fijada de desarrollo) no cuentan."""
    from modulos.plazos.infraestructura.consultas import alerta_por_etapa

    expediente = datos["expediente"]
    expediente.etapa_actual = datos["por_vencer"]
    expediente.save(update_fields=["etapa_actual"])
    call_command("revisar_plazos")
    ids = [datos["por_vencer"].id, datos["vencida"].id, datos["lejana"].id]
    assert alerta_por_etapa(ids, AHORA) == {
        datos["por_vencer"].id: "POR_VENCER", datos["vencida"].id: "VENCIDO",
    }
    assert alerta_por_etapa(ids, AHORA - timedelta(minutes=1)) == {}

    comision = APIClient()
    comision.post("/api/v1/auth/login", {"usuario": "50000102", "clave": CLAVE}, format="json")
    fila = comision.get("/api/v1/expedientes").json()["resultados"][0]
    assert fila["codigo"] == expediente.codigo and fila["alerta_plazo"] == "POR_VENCER"
    assert Expediente.objects.get(pk=expediente.pk).estado == "EN_COMISION"
