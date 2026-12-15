"""Contrato de POST /bachiller/solicitudes y POST /documentos/{id}/reintentar-verificacion (T063).

Comprueba, contra contracts/api-sistema.yaml y sin cambiar el comportamiento:
- los códigos de respuesta publicados por cada ruta son los del contrato;
- 201 de la solicitud: las claves de `ExpedienteDetalle` (resumen y detalle), sus requisitos,
  acciones disponibles y etapas;
- 200 del reintento: las claves de `Documento`, con `verificacion_externa` dentro de su enumeración;
- los errores 400, 403, 409 y 503 de la solicitud y 404 y 409 del reintento devuelven `Problema`
  con un `codigo` documentado en el contrato.
Los servicios externos se sustituyen por dobles. Requiere PostgreSQL.
"""

import io
from datetime import date
from typing import Any

import pytest
from rest_framework.test import APIClient

from demo.datos_bachiller import crear_plazos, crear_requisitos
from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.identidad.infraestructura.modelos import AsignacionRol, Estudiante, Rol, Usuario
from modulos.integraciones.aplicacion.puertos import SituacionAcademica, VerificacionRecibo

from .test_esquema_api import PREFIJO, contrato, generado, operaciones

pytestmark = pytest.mark.django_db
CLAVE = "Clave-de-prueba-123"


def esquema(nombre: str) -> dict[str, Any]:
    datos: dict[str, Any] = contrato()["components"]["schemas"][nombre]
    return datos


def propiedades(nombre: str) -> set[str]:
    return set(esquema(nombre)["properties"])


def detalle_propiedades() -> dict[str, Any]:
    resumen, extra = esquema("ExpedienteDetalle")["allOf"]
    assert resumen["$ref"].endswith("/ExpedienteResumen")
    return {**esquema("ExpedienteResumen")["properties"], **extra["properties"]}


def codigos_documentados() -> set[str]:
    return set(esquema("Problema")["properties"]["codigo"]["examples"])


class Registro:
    disponible = True

    def situacion(self, codigo: str) -> SituacionAcademica | None:
        if not self.disponible:
            raise ServicioExternoNoDisponible("No disponible.")
        return SituacionAcademica(
            "E-0001",
            "60000001",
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


class Pagos:
    def verificar_recibo(self, numero: str, concepto: str, dni: str) -> VerificacionRecibo:
        return VerificacionRecibo(numero, True, concepto, 150.0, date(2026, 11, 20), None)


@pytest.fixture(autouse=True)
def documentos_temporales(settings: Any, tmp_path: Any) -> None:
    settings.DOCUMENTOS_DIR = str(tmp_path)
    settings.STORAGE_BACKEND = "local"


@pytest.fixture
def registro(monkeypatch: pytest.MonkeyPatch) -> Registro:
    doble = Registro()
    monkeypatch.setattr("modulos.bachiller.api.vistas.RegistroAcademicoHttp", lambda: doble)
    monkeypatch.setattr("modulos.bachiller.infraestructura.verificadores.PagosHttp", Pagos)
    return doble


def usuario(dni: str, **asignacion: Any) -> Usuario:
    nuevo = Usuario.objects.create_user(
        dni=dni,
        correo=f"{dni}@ejemplo.test",
        password=CLAVE,
        nombres="Persona",
        apellido_paterno="Ficticia",
        apellido_materno="Contrato",
    )
    AsignacionRol.objects.create(usuario=nuevo, **asignacion)
    return nuevo


@pytest.fixture
def estudiante(db: Any) -> Usuario:
    facultad = Facultad.objects.create(codigo="FIC", nombre="Facultad Ficticia")
    escuela = EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EPF", nombre="Escuela Ficticia"
    )
    crear_requisitos([(escuela, True, "")])
    crear_plazos()
    alumno = usuario("60000001", rol=Rol.ESTUDIANTE, escuela=escuela)
    Estudiante.objects.create(usuario=alumno, codigo="E-0001", escuela=escuela)
    return alumno


def cliente(persona: Usuario) -> APIClient:
    c = APIClient()
    assert (
        c.post(
            f"{PREFIJO}/auth/login", {"usuario": persona.dni, "clave": CLAVE}, format="json"
        ).status_code
        == 200
    )
    return c


def test_codigos_publicados_iguales_al_contrato() -> None:
    publicados = operaciones(generado()["paths"], PREFIJO)
    documentados = operaciones(contrato()["paths"])
    for clave in (
        ("/bachiller/solicitudes", "post"),
        ("/documentos/{id}/reintentar-verificacion", "post"),
    ):
        assert publicados[clave] == documentados[clave], clave


def test_la_solicitud_creada_cumple_expediente_detalle(
    estudiante: Usuario, registro: Registro
) -> None:
    respuesta = cliente(estudiante).post(f"{PREFIJO}/bachiller/solicitudes")
    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    propiedades_detalle = detalle_propiedades()
    # Toda clave documentada está presente.
    assert set(propiedades_detalle) <= set(cuerpo)
    requisito = propiedades_detalle["requisitos"]["items"]["properties"]
    assert all(set(requisito) <= set(r) for r in cuerpo["requisitos"])
    accion = propiedades_detalle["acciones_disponibles"]["items"]["properties"]
    tipos = set(accion["tipo"]["enum"])
    assert cuerpo["acciones_disponibles"]
    assert all(
        set(accion) - {"tipo_decision"} <= set(a) and a["tipo"] in tipos
        for a in cuerpo["acciones_disponibles"]
    )
    assert all(propiedades("Etapa") == set(e) for e in cuerpo["etapas"])
    assert cuerpo["procedimiento"] in esquema("Procedimiento")["enum"]


def test_errores_de_la_solicitud_con_codigo_documentado(
    estudiante: Usuario, registro: Registro
) -> None:
    documentados = codigos_documentados()
    alumno = cliente(estudiante)
    registro.disponible = False
    caida = alumno.post(f"{PREFIJO}/bachiller/solicitudes")
    assert caida.status_code == 503 and caida.json()["codigo"] in documentados
    registro.disponible = True
    assert alumno.post(f"{PREFIJO}/bachiller/solicitudes").status_code == 201
    en_curso = alumno.post(f"{PREFIJO}/bachiller/solicitudes")
    assert en_curso.status_code == 409 and en_curso.json()["codigo"] == "SOLICITUD_EN_CURSO"
    director = usuario("60000002", rol=Rol.DIRECTOR_ESCUELA, escuela=estudiante.estudiante.escuela)
    prohibido = cliente(director).post(f"{PREFIJO}/bachiller/solicitudes")
    assert prohibido.status_code == 403 and prohibido.json()["codigo"] in documentados
    sin_ficha = cliente(
        usuario("60000003", rol=Rol.ESTUDIANTE, escuela=estudiante.estudiante.escuela)
    ).post(f"{PREFIJO}/bachiller/solicitudes")
    assert sin_ficha.status_code == 400
    assert sin_ficha.json()["codigo"] == "FICHA_ESTUDIANTE_REQUERIDA" in codigos_documentados()
    for respuesta in (caida, en_curso, prohibido, sin_ficha):
        assert set(respuesta.json()) <= propiedades("Problema") | {"campos"}


def test_reintento_cumple_documento_y_sus_errores(estudiante: Usuario, registro: Registro) -> None:
    alumno = cliente(estudiante)
    expediente = alumno.post(f"{PREFIJO}/bachiller/solicitudes").json()["id"]
    archivo = io.BytesIO(b"%PDF-1.4\n% ficticio\n")
    archivo.name = "recibo.pdf"
    recibo = alumno.post(
        f"{PREFIJO}/expedientes/{expediente}/documentos",
        {
            "clase": "REQUISITO",
            "tipo_requisito": "BAC_RECIBO_PAGO",
            "archivo": archivo,
            "datos": '{"numero_recibo": "REC-1"}',
        },
        format="multipart",
    ).json()

    respuesta = alumno.post(f"{PREFIJO}/documentos/{recibo['id']}/reintentar-verificacion")
    assert respuesta.status_code == 200
    documento = respuesta.json()
    assert set(documento) == propiedades("Documento")
    estados = esquema("Documento")["properties"]["verificacion_externa"]["enum"]
    assert documento["verificacion_externa"] == "VERIFICADO" and "VERIFICADO" in estados

    otra_vez = alumno.post(f"{PREFIJO}/documentos/{recibo['id']}/reintentar-verificacion")
    assert otra_vez.status_code == 409 and otra_vez.json()["codigo"] == "VERIFICACION_NO_APLICA"
    assert "VERIFICACION_NO_APLICA" in codigos_documentados()
    inexistente = alumno.post(
        f"{PREFIJO}/documentos/00000000-0000-0000-0000-000000000000/reintentar-verificacion"
    )
    assert inexistente.status_code == 404 and inexistente.json()["codigo"] in codigos_documentados()
