"""Recorrido completo del grado de bachiller por la API (T062; US1; SC-001, SC-007).

Con el procedimiento real inscrito, datos ficticios y los servicios externos sustituidos por
dobles: crear la solicitud, rechazo por requisito faltante, verificación del recibo (incluido el
servicio no disponible y el reintento), envío, recepción por Mesa de Partes, derivación,
observación y subsanación, dictamen, elevación, acto de Facultad, conformidad y acuerdo hasta
GRADO_CONFERIDO. Cada cambio queda en la auditoría con usuario y rol activo.
"""

import io
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from rest_framework.test import APIClient

from demo.datos_bachiller import crear_plazos, crear_requisitos
from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.expedientes.infraestructura.modelos import Expediente
from modulos.identidad.infraestructura.modelos import AsignacionRol, Estudiante, Rol, Usuario
from modulos.integraciones.aplicacion.puertos import SituacionAcademica, VerificacionRecibo

pytestmark = pytest.mark.django_db
CLAVE = "Clave-de-prueba-123"
LIMA = ZoneInfo("America/Lima")
# Art. 10 a), e)–h) e i) (la escuela de la prueba no cursó idiomas en su plan, Art. 9).
REQUISITOS = (
    "BAC_SOLICITUD",
    "BAC_CERTIFICADO_ESTUDIOS",
    "BAC_DJ_ANTECEDENTES",
    "BAC_FOTOGRAFIAS",
    "BAC_DJ_NO_ADEUDO",
    "BAC_IDIOMA_INDI",
)
# Art. 10 c) y d): datos que se consignan.
DATOS = {"BAC_ANIO_CULMINACION": "2024", "BAC_FECHA_PRIMERA_MATRICULA": "2019-03-18"}


class RegistroFalso:
    disponible = True

    def situacion(self, codigo: str) -> SituacionAcademica | None:
        if not self.disponible:
            raise ServicioExternoNoDisponible("No disponible.")
        if codigo != "E-0001":
            return None
        return SituacionAcademica(
            "E-0001",
            "50000001",
            "EPF",
            True,
            200,
            200,
            True,
            2019,
            2024,
            False,
            True,
            "ESCUELA",
            "Inglés",
        )


class PagosFalso:
    disponible = True

    def verificar_recibo(self, numero: str, concepto: str, dni: str) -> VerificacionRecibo:
        if not self.disponible:
            raise ServicioExternoNoDisponible("No disponible.")
        valido = numero == "REC-1" and concepto == "GRADO_BACHILLER" and dni == "50000001"
        return VerificacionRecibo(
            numero,
            valido,
            concepto,
            150.0,
            date(2026, 11, 20),
            None if valido else "El recibo no existe.",
        )


@pytest.fixture(autouse=True)
def documentos_temporales(settings: Any, tmp_path: Any) -> None:
    settings.DOCUMENTOS_DIR = str(tmp_path)
    settings.STORAGE_BACKEND = "local"


@pytest.fixture
def servicios(monkeypatch: pytest.MonkeyPatch) -> tuple[RegistroFalso, PagosFalso]:
    registro, pagos = RegistroFalso(), PagosFalso()
    monkeypatch.setattr("modulos.bachiller.api.vistas.RegistroAcademicoHttp", lambda: registro)
    monkeypatch.setattr("modulos.bachiller.infraestructura.verificadores.PagosHttp", lambda: pagos)
    return registro, pagos


@pytest.fixture
def personas(db: Any) -> dict[str, Usuario]:
    facultad = Facultad.objects.create(codigo="FIC", nombre="Facultad Ficticia")
    escuela = EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EPF", nombre="Escuela Ficticia"
    )
    crear_requisitos([(escuela, False, "inglés")])
    crear_plazos()
    datos = {
        "estudiante": ("50000001", {"rol": Rol.ESTUDIANTE, "escuela": escuela}),
        "mesa": ("50000002", {"rol": Rol.MESA_PARTES, "facultad": facultad}),
        "director": ("50000003", {"rol": Rol.DIRECTOR_ESCUELA, "escuela": escuela}),
        "comision": ("50000004", {"rol": Rol.COMISION_DICTAMINADORA, "facultad": facultad}),
        "personal": ("50000005", {"rol": Rol.PERSONAL_ADMINISTRATIVO, "facultad": facultad}),
        "unidad": ("50000006", {"rol": Rol.UNIDAD_CGT}),
    }
    personas = {}
    for nombre, (dni, asignacion) in datos.items():
        usuario = Usuario.objects.create_user(
            dni=dni,
            correo=f"{nombre}@ejemplo.test",
            password=CLAVE,
            nombres=nombre.title(),
            apellido_paterno="Ficticio",
            apellido_materno="Prueba",
        )
        AsignacionRol.objects.create(usuario=usuario, **asignacion)
        personas[nombre] = usuario
    Estudiante.objects.create(usuario=personas["estudiante"], codigo="E-0001", escuela=escuela)
    return personas


def cliente(usuario: Usuario) -> APIClient:
    c = APIClient()
    assert (
        c.post(
            "/api/v1/auth/login", {"usuario": usuario.dni, "clave": CLAVE}, format="json"
        ).status_code
        == 200
    )
    return c


def pdf(nombre: str) -> io.BytesIO:
    archivo = io.BytesIO(b"%PDF-1.4\n% ficticio\n")
    archivo.name = nombre
    return archivo


def test_recorrido_completo_hasta_grado_conferido(
    personas: dict[str, Usuario], servicios: tuple[RegistroFalso, PagosFalso]
) -> None:
    registro, pagos = servicios
    est = cliente(personas["estudiante"])

    # Servicio académico caído: no se crea nada.
    registro.disponible = False
    caida = est.post("/api/v1/bachiller/solicitudes")
    assert caida.status_code == 503 and not Expediente.objects.exists()
    registro.disponible = True

    creada = est.post("/api/v1/bachiller/solicitudes")
    assert creada.status_code == 201, creada.content
    detalle = creada.json()
    eid = detalle["id"]
    assert detalle["estado"] == "BORRADOR" and detalle["codigo"].startswith("BAC-")
    codigos = {r["codigo"] for r in detalle["requisitos"]}
    assert codigos == {*REQUISITOS, *DATOS, "BAC_RECIBO_PAGO"}
    assert est.post("/api/v1/bachiller/solicitudes").json()["codigo"] == "SOLICITUD_EN_CURSO"
    base = f"/api/v1/expedientes/{eid}"

    # Requisito faltante: se indica cuál.
    for codigo in REQUISITOS:
        r = est.post(
            f"{base}/documentos",
            {"clase": "REQUISITO", "tipo_requisito": codigo, "archivo": pdf(f"{codigo}.pdf")},
            format="multipart",
        )
        assert r.status_code == 201, r.content
    for codigo, valor in DATOS.items():
        r = est.post(
            f"{base}/documentos",
            {"clase": "REQUISITO", "tipo_requisito": codigo, "datos": f'{{"valor": "{valor}"}}'},
            format="multipart",
        )
        assert r.status_code == 201, r.content
    falta = est.post(f"{base}/enviar")
    assert falta.status_code == 400 and list(falta.json()["campos"]) == ["BAC_RECIBO_PAGO"]

    # Recibo: servicio de pagos caído → NO_DISPONIBLE; reintento → VERIFICADO.
    recibo = est.post(
        f"{base}/documentos",
        {
            "clase": "REQUISITO",
            "tipo_requisito": "BAC_RECIBO_PAGO",
            "archivo": pdf("recibo.pdf"),
            "datos": '{"numero_recibo": "REC-1"}',
        },
        format="multipart",
    )
    assert recibo.status_code == 201, recibo.content
    doc = recibo.json()["id"]
    assert recibo.json()["verificacion_externa"] == "PENDIENTE"
    pagos.disponible = False
    assert (
        est.post(f"/api/v1/documentos/{doc}/reintentar-verificacion").json()["verificacion_externa"]
        == "NO_DISPONIBLE"
    )
    pagos.disponible = True
    assert (
        est.post(f"/api/v1/documentos/{doc}/reintentar-verificacion").json()["verificacion_externa"]
        == "VERIFICADO"
    )

    assert est.post(f"{base}/enviar").status_code == 200
    assert est.get(base).json()["estado"] == "PENDIENTE_RECEPCION_FISICA"

    # Mesa de Partes: recepción física con fecha oficial y número.
    mesa = cliente(personas["mesa"])
    pendientes = mesa.get("/api/v1/mesa-partes/pendientes").json()
    assert [p["id"] for p in pendientes] == [eid]
    recibido = mesa.post(
        "/api/v1/mesa-partes/recepciones",
        {
            "expediente_id": eid,
            "numero_expediente_oficial": "EXP-2026-0042",
            "fecha_oficial": datetime(2026, 12, 10, 9, 0, tzinfo=LIMA).isoformat(),
            "constancia": pdf("constancia.pdf"),
        },
        format="multipart",
    )
    assert recibido.status_code == 201, recibido.content
    visto = est.get(base).json()
    assert visto["estado"] == "EN_ESCUELA"
    assert visto["numero_expediente_oficial"] == "EXP-2026-0042"

    def transitar(quien: str, accion: str) -> None:
        r = cliente(personas[quien]).post(f"{base}/transiciones", {"accion": accion}, format="json")
        assert r.status_code == 200, (accion, r.content)

    def decidir(quien: str, tipo: str, clase: str, resultado: str = "FAVORABLE") -> None:
        c = cliente(personas[quien])
        emitido = c.post(
            f"{base}/documentos",
            {
                "clase": clase,
                "numero": f"{tipo}-001",
                "fecha_emision": "2026-12-11",
                "archivo": pdf(f"{tipo}.pdf"),
            },
            format="multipart",
        )
        assert emitido.status_code == 201, (tipo, emitido.content)
        r = c.post(
            f"{base}/decisiones",
            {"tipo": tipo, "resultado": resultado, "documento_id": emitido.json()["id"]},
            format="json",
        )
        assert r.status_code == 201, (tipo, r.content)

    # Solo el Director deriva; Mesa de Partes no puede.
    assert (
        mesa.post(f"{base}/transiciones", {"accion": "DERIVAR_COMISION"}, format="json").status_code
        == 403
    )
    transitar("director", "DERIVAR_COMISION")

    # Observación y subsanación.
    comision = cliente(personas["comision"])
    obs = comision.post(
        f"{base}/observaciones", {"observaciones": ["Documento a) ilegible"]}, format="json"
    )
    assert obs.status_code == 201, obs.content
    detalle = est.get(base).json()
    assert detalle["estado"] == "OBSERVADO"
    assert [o["texto"] for o in detalle["observaciones_pendientes"]] == ["Documento a) ilegible"]
    nuevo = est.post(
        f"{base}/documentos",
        {
            "clase": "REQUISITO",
            "tipo_requisito": "BAC_CERTIFICADO_ESTUDIOS",
            "archivo": pdf("a-legible.pdf"),
        },
        format="multipart",
    )
    assert nuevo.status_code == 201
    assert (
        est.post(
            f"/api/v1/observaciones/{obs.json()[0]['id']}/levantar",
            {"comentario": "Se adjuntó una copia legible."},
            format="json",
        ).status_code
        == 200
    )
    transitar("estudiante", "SUBSANAR")

    # Decisiones (🔒): ninguna transición la decide el sistema.
    assert comision.post(
        f"{base}/transiciones", {"accion": "DICTAMINAR"}, format="json"
    ).status_code in (403, 409)
    # Un dictamen desfavorable queda registrado y no mueve el estado (Art. 11 no dice qué sigue).
    decidir("comision", "DICTAMEN_COMISION", "DICTAMEN", "DESFAVORABLE")
    assert est.get(base).json()["estado"] == "EN_COMISION"
    decidir("comision", "DICTAMEN_COMISION", "DICTAMEN")
    transitar("director", "ELEVAR_DECANATO")
    facultad = est.get(base).json()
    assert facultad["estado"] == "EN_FACULTAD" and facultad["etapa_actual"] == "BAC_FACULTAD"
    assert facultad["vence"]  # 07 días hábiles desde la elevación (Art. 12)
    etapas = {e["codigo"]: e for e in facultad["etapas"]}
    # Art. 11: la Comisión cuenta desde que recibe el expediente; la Escuela, sin evento definido.
    assert etapas["BAC_COMISION"]["vence"] is not None
    assert etapas["BAC_ESCUELA"]["vence"] is None
    decidir("personal", "ACTO_FACULTAD", "ACTO_ADMINISTRATIVO")
    decidir("unidad", "CONFORMIDAD_UNIDAD_CGT", "ACTO_ADMINISTRATIVO")
    decidir("unidad", "ACUERDO_CONSEJO_UNIVERSITARIO", "RESOLUCION")

    final = est.get(base).json()
    assert final["estado"] == "GRADO_CONFERIDO"
    assert Expediente.objects.get(pk=eid).cerrado_en is not None
    historial = est.get(f"{base}/historial").json()
    assert len(historial) >= 8

    acciones = list(
        RegistroAuditoria.objects.filter(expediente_id=eid).values_list("accion", "rol_activo")
    )
    assert ("EXPEDIENTE_CREADO", "ESTUDIANTE") in acciones
    assert ("EXPEDIENTE_ENVIADO", "ESTUDIANTE") in acciones
    assert {r for _, r in acciones} >= {
        "ESTUDIANTE",
        "MESA_PARTES",
        "DIRECTOR_ESCUELA",
        "COMISION_DICTAMINADORA",
        "PERSONAL_ADMINISTRATIVO",
        "UNIDAD_CGT",
    }


def test_creacion_rechazada_sin_ficha_o_con_datos_discrepantes(
    personas: dict[str, Usuario], servicios: tuple[RegistroFalso, PagosFalso]
) -> None:
    Estudiante.objects.filter(usuario=personas["estudiante"]).update(codigo="OTRO")
    r = cliente(personas["estudiante"]).post("/api/v1/bachiller/solicitudes")
    assert r.status_code == 400 and r.json()["codigo"] == "ESTUDIANTE_NO_REGISTRADO"
    Estudiante.objects.filter(usuario=personas["estudiante"]).delete()
    r = cliente(personas["estudiante"]).post("/api/v1/bachiller/solicitudes")
    assert r.status_code == 400 and r.json()["codigo"] == "FICHA_ESTUDIANTE_REQUERIDA"
    assert cliente(personas["director"]).post("/api/v1/bachiller/solicitudes").status_code == 403
