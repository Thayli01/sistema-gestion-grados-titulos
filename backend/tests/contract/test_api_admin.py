"""Forma de las respuestas de sesión y de administración de usuarios frente al contrato (parte
de usuarios de T079; primer ciclo funcional). Requiere PostgreSQL.

Comprueba que las claves de cada respuesta real sean exactamente las propiedades del esquema
publicado en contracts/api-sistema.yaml (`Sesion`, `AsignacionRol`, `UsuarioAdmin`) y que los
valores de `acciones` pertenezcan a `Accion`.
"""

from typing import Any

import pytest
from rest_framework.test import APIClient

from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.identidad.api.administracion import UsuarioNuevoSerializer
from modulos.identidad.infraestructura.modelos import AsignacionRol, Rol, Usuario

from .test_esquema_api import contrato

pytestmark = pytest.mark.django_db
CLAVE = "Clave-de-prueba-123"


def esquema(nombre: str) -> dict[str, Any]:
    datos: dict[str, Any] = contrato()["components"]["schemas"][nombre]
    return datos


def propiedades(nombre: str) -> set[str]:
    return set(esquema(nombre)["properties"])


@pytest.fixture
def cliente_admin(db: Any) -> APIClient:
    admin = Usuario.objects.create_user(
        dni="71234567", correo="admin@ejemplo.test", password=CLAVE, nombres="Admin",
        apellido_paterno="Ficticio", apellido_materno="Prueba",
    )
    AsignacionRol.objects.create(usuario=admin, rol=Rol.ADMINISTRADOR)
    cliente = APIClient(enforce_csrf_checks=True)
    cliente.get("/api/v1/auth/sesion")
    cliente.post("/api/v1/auth/login", {"usuario": admin.dni, "clave": CLAVE}, format="json",
                 HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)
    cliente.credentials(HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)
    return cliente


def test_la_sesion_cumple_el_esquema(cliente_admin: APIClient) -> None:
    sesion = cliente_admin.get("/api/v1/auth/sesion").json()
    assert set(sesion) == propiedades("Sesion")
    assert set(sesion["rol_activo"]) == propiedades("AsignacionRol")
    assert set(sesion["acciones"]) <= set(esquema("Accion")["enum"])
    assert sesion["acciones"]


def test_usuarios_y_asignaciones_cumplen_el_esquema(cliente_admin: APIClient) -> None:
    facultad = Facultad.objects.create(codigo="FIC", nombre="Facultad Ficticia")
    escuela = EscuelaProfesional.objects.create(facultad=facultad, codigo="EPF",
                                                nombre="Escuela Ficticia")
    creado = cliente_admin.post("/api/v1/admin/usuarios", {
        "dni": "81234567", "nombres": "Nueva", "apellido_paterno": "Persona",
        "apellido_materno": "Ficticia", "correo": "nueva@ejemplo.test",
        "clave": "Otra-clave-segura-456",
    }, format="json").json()
    assert set(creado) == propiedades("UsuarioAdmin")
    asignacion = cliente_admin.post(
        f"/api/v1/admin/usuarios/{creado['id']}/roles",
        {"rol": "ESTUDIANTE", "escuela_id": escuela.pk, "codigo_estudiante": "E-1"},
        format="json",
    ).json()
    assert set(asignacion) == propiedades("AsignacionRol")
    revocada = cliente_admin.post(
        f"/api/v1/admin/asignaciones-rol/{asignacion['id']}/revocar"
    ).json()
    assert set(revocada) == propiedades("AsignacionRol")
    pagina = cliente_admin.get("/api/v1/admin/usuarios").json()
    assert set(pagina) == {"total", "resultados"}
    fila = next(u for u in pagina["resultados"] if u["id"] == creado["id"])
    ficha = esquema("UsuarioAdmin")["properties"]["ficha_estudiante"]["oneOf"][0]
    assert set(fila["ficha_estudiante"]) == set(ficha["properties"])
    assert set(UsuarioNuevoSerializer().fields) == set(esquema("UsuarioNuevo")["properties"])


# --- Catálogos, auditoría y tareas (T079: resto de las rutas de administración) ---------------

CATALOGOS = ("facultades", "escuelas", "requisitos", "plazos", "dias-no-laborables")


def test_catalogos_cumplen_el_contrato(cliente_admin: APIClient) -> None:
    ruta = contrato()["paths"]["/admin/catalogos/{catalogo}"]
    assert tuple(ruta["parameters"][0]["schema"]["enum"]) == CATALOGOS
    facultad = cliente_admin.post("/api/v1/admin/catalogos/facultades",
                                  {"codigo": "FCT", "nombre": "Facultad Contrato"},
                                  format="json")
    assert facultad.status_code == 201
    escuela = cliente_admin.post("/api/v1/admin/catalogos/escuelas", {
        "codigo": "ECT", "nombre": "Escuela Contrato", "facultad": facultad.json()["id"],
    }, format="json")
    assert escuela.status_code == 201
    for catalogo in CATALOGOS:
        filas = cliente_admin.get(f"/api/v1/admin/catalogos/{catalogo}").json()
        assert isinstance(filas, list)
        assert all("id" in f for f in filas)
    modificada = cliente_admin.put(f"/api/v1/admin/catalogos/facultades/{facultad.json()['id']}",
                                   {"nombre": "Renombrada"}, format="json")
    assert modificada.status_code == 200 and set(modificada.json()) == set(facultad.json())
    # Códigos de error documentados para POST y PUT.
    put = contrato()["paths"]["/admin/catalogos/{catalogo}/{id}"]["put"]["responses"]
    assert {"200", "400", "403", "404", "409"} <= set(put)
    assert cliente_admin.put(f"/api/v1/admin/catalogos/facultades/{facultad.json()['id']}",
                             {"codigo": "X"}, format="json").json()["codigo"] == (
        "CAMPO_NO_MODIFICABLE"
    )
    assert cliente_admin.post("/api/v1/admin/catalogos/facultades",
                              {"codigo": "FCT", "nombre": "Repetida"},
                              format="json").json()["codigo"] == "ELEMENTO_DUPLICADO"


def test_auditoria_cumple_el_esquema(cliente_admin: APIClient) -> None:
    cliente_admin.post("/api/v1/admin/catalogos/facultades",
                       {"codigo": "FAU", "nombre": "Facultad Auditada"}, format="json")
    registros = cliente_admin.get("/api/v1/auditoria").json()
    assert registros
    assert all(set(r) == propiedades("RegistroAuditoria") for r in registros)
    parametros = {p["name"] for p in contrato()["paths"]["/auditoria"]["get"]["parameters"]}
    assert parametros == {"usuario", "accion", "desde", "hasta"}
    invalido = cliente_admin.get("/api/v1/auditoria", {"desde": "ayer"})
    assert invalido.status_code == 400
    assert set(invalido.json()) == {"codigo", "mensaje", "campos"}  # ProblemaValidacion


def test_ultima_ejecucion_cumple_el_esquema(cliente_admin: APIClient) -> None:
    from django.core.management import call_command

    vacia = cliente_admin.get("/api/v1/admin/tareas/revisar-plazos/ultima-ejecucion").json()
    assert vacia == {"ultima": None, "ultima_exitosa": None, "advertencia": True}
    call_command("revisar_plazos", stdout=None)
    datos = cliente_admin.get("/api/v1/admin/tareas/revisar-plazos/ultima-ejecucion").json()
    esperado = contrato()["paths"]["/admin/tareas/{tarea}/ultima-ejecucion"]["get"][
        "responses"]["200"]["content"]["application/json"]["schema"]["properties"]
    assert set(datos) == set(esperado)
    assert set(datos["ultima"]) == propiedades("EjecucionTarea")
    assert datos["ultima"]["estado"] in esquema("EjecucionTarea")["properties"]["estado"]["enum"]
    assert datos["advertencia"] is False
