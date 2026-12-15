"""Administración de catálogos y consulta general de auditoría (T083, T084; FR-027, FR-029).

Contra PostgreSQL: alta y modificación de cada catálogo, validación de campos, código no
modificable, plazo por escuela solo como ajuste de uno general, duplicados (409), invalidación
de la caché por versión, auditoría con el rol activo, acceso solo del administrador y filtros de
`/auditoria`.
"""

from collections.abc import Callable
from typing import Any

import pytest
from rest_framework.test import APIClient

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.catalogos.infraestructura.modelos import (
    EscuelaProfesional,
    Facultad,
    ParametroPlazo,
    VersionCacheCatalogo,
)
from modulos.identidad.infraestructura.modelos import Rol, Usuario
from tests.integration.admin.test_admin_usuarios_catalogos import (  # noqa: F401 - fixtures
    admin,
    cliente_admin,
    cliente_de,
    crear_usuario,
    escuela,
    facultad,
)

pytestmark = pytest.mark.django_db
C = "/api/v1/admin/catalogos"


def version(catalogo: str) -> int:
    fila = VersionCacheCatalogo.objects.filter(catalogo=catalogo).first()
    return fila.version if fila else 0


def test_alta_y_modificacion_de_facultades_y_escuelas(
    cliente_admin: APIClient, facultad: Facultad, admin: Usuario  # noqa: F811
) -> None:
    antes = version("facultades")
    creada = cliente_admin.post(f"{C}/facultades", {"codigo": "FNU", "nombre": "Facultad Nueva"},
                                format="json")
    assert creada.status_code == 201, creada.content
    fid = creada.json()["id"]
    assert creada.json()["activa"] is True
    assert version("facultades") > antes  # la caché del catálogo queda invalidada
    duplicada = cliente_admin.post(f"{C}/facultades", {"codigo": "FNU", "nombre": "Otra"},
                                   format="json")
    assert duplicada.status_code == 409 and duplicada.json()["codigo"] == "ELEMENTO_DUPLICADO"

    sin_nombre = cliente_admin.post(f"{C}/escuelas", {"codigo": "ENU", "facultad": fid},
                                    format="json")
    assert sin_nombre.status_code == 400 and "nombre" in sin_nombre.json()["campos"]
    escuela_nueva = cliente_admin.post(f"{C}/escuelas", {
        "codigo": "ENU", "nombre": "Escuela Nueva", "facultad": fid, "permite_tesis_grupal": True,
    }, format="json")
    assert escuela_nueva.status_code == 201, escuela_nueva.content
    eid = escuela_nueva.json()["id"]

    desactivada = cliente_admin.put(f"{C}/facultades/{fid}", {"activa": False}, format="json")
    assert desactivada.status_code == 200 and desactivada.json()["activa"] is False
    codigo = cliente_admin.put(f"{C}/escuelas/{eid}", {"codigo": "XXX"}, format="json")
    assert codigo.status_code == 400 and codigo.json()["codigo"] == "CAMPO_NO_MODIFICABLE"
    assert cliente_admin.put(f"{C}/escuelas/99999", {"nombre": "X"},
                             format="json").status_code == 404
    assert cliente_admin.put(f"{C}/otro/1", {"nombre": "X"}, format="json").status_code == 404

    registros = RegistroAuditoria.objects.filter(accion__startswith="CATALOGO_")
    assert registros.filter(accion="CATALOGO_CREADO", entidad="Catalogo:facultades").exists()
    modificado = registros.get(accion="CATALOGO_MODIFICADO", entidad="Catalogo:facultades")
    assert modificado.resumen["campos"] == ["activa"]
    assert modificado.rol_activo == "ADMINISTRADOR" and modificado.usuario_id == admin.pk


def test_plazos_requisitos_y_dias_no_laborables(
    cliente_admin: APIClient, escuela: EscuelaProfesional  # noqa: F811
) -> None:
    general = ParametroPlazo.objects.create(
        codigo="BAC_COMISION", descripcion="Dictamen de la Comisión", articulo="Art. 11",
        cantidad=5, unidad="DIAS_HABILES",
    )
    cero = cliente_admin.put(f"{C}/plazos/{general.pk}", {"cantidad": 0}, format="json")
    assert cero.status_code == 400 and "cantidad" in cero.json()["campos"]
    seis = cliente_admin.put(f"{C}/plazos/{general.pk}", {"cantidad": 6}, format="json")
    assert seis.status_code == 200 and seis.json()["cantidad"] == 6
    # Ajuste por escuela (Art. 1): solo de un plazo general existente.
    inexistente = cliente_admin.post(f"{C}/plazos", {
        "codigo": "INVENTADO", "descripcion": "x", "articulo": "Art. 1", "cantidad": 3,
        "unidad": "DIAS_HABILES", "escuela": escuela.pk,
    }, format="json")
    assert inexistente.status_code == 400 and "codigo" in inexistente.json()["campos"]
    ajuste = cliente_admin.post(f"{C}/plazos", {
        "codigo": "BAC_COMISION", "descripcion": "Ajuste de la escuela", "articulo": "Art. 1",
        "cantidad": 4, "unidad": "DIAS_HABILES", "escuela": escuela.pk,
    }, format="json")
    assert ajuste.status_code == 201, ajuste.content
    assert ajuste.json()["escuela"] == str(escuela.pk)
    repetido = cliente_admin.post(f"{C}/plazos", {
        "codigo": "BAC_COMISION", "descripcion": "Otro ajuste", "articulo": "Art. 1",
        "cantidad": 2, "unidad": "DIAS_HABILES", "escuela": escuela.pk,
    }, format="json")
    assert repetido.status_code == 409 and repetido.json()["codigo"] == "ELEMENTO_DUPLICADO"

    requisito = cliente_admin.post(f"{C}/requisitos", {
        "procedimiento": "BACHILLER", "subproceso": "PROYECTO", "codigo": "BAC_EXTRA",
        "descripcion": "Requisito ficticio", "articulo": "Art. 1", "tipo_dato": "ARCHIVO_PDF",
    }, format="json")
    assert requisito.status_code == 400 and "subproceso" in requisito.json()["campos"]
    requisito = cliente_admin.post(f"{C}/requisitos", {
        "procedimiento": "BACHILLER", "codigo": "BAC_EXTRA", "descripcion": "Requisito ficticio",
        "articulo": "Art. 1", "tipo_dato": "ARCHIVO_PDF", "escuela": escuela.pk,
    }, format="json")
    assert requisito.status_code == 201, requisito.content
    rid = requisito.json()["id"]
    no_vigente = cliente_admin.put(f"{C}/requisitos/{rid}", {"vigente": False}, format="json")
    assert no_vigente.status_code == 200 and no_vigente.json()["vigente"] is False
    assert cliente_admin.put(f"{C}/requisitos/{rid}", {"procedimiento": "TITULACION_TESIS"},
                             format="json").json()["codigo"] == "CAMPO_NO_MODIFICABLE"

    antes = version("dias-no-laborables")
    dia = cliente_admin.post(f"{C}/dias-no-laborables", {
        "fecha": "2027-06-29", "descripcion": "Feriado ficticio", "alcance": "NACIONAL",
    }, format="json")
    assert dia.status_code == 201, dia.content
    assert version("dias-no-laborables") > antes
    otra = cliente_admin.post(f"{C}/dias-no-laborables", {
        "fecha": "2027-06-29", "descripcion": "Repetido", "alcance": "NACIONAL",
    }, format="json")
    assert otra.status_code == 409
    mala = cliente_admin.post(f"{C}/dias-no-laborables", {
        "fecha": "29/06/2027", "descripcion": "Formato", "alcance": "LUNAR",
    }, format="json")
    assert mala.status_code == 400 and {"fecha", "alcance"} <= set(mala.json()["campos"])


@pytest.mark.parametrize("rol", [Rol.DECANO, Rol.ESTUDIANTE, Rol.UNIDAD_CGT])
def test_solo_el_administrador_administra_catalogos_y_consulta_auditoria(
    rol: Rol, crear_usuario: Callable[..., Usuario], facultad: Facultad,  # noqa: F811
    escuela: EscuelaProfesional,  # noqa: F811
) -> None:
    ambito: dict[str, Any] = {}
    if rol is Rol.DECANO:
        ambito = {"facultad": facultad}
    if rol is Rol.ESTUDIANTE:
        ambito = {"escuela": escuela}
    c = cliente_de(crear_usuario({"rol": rol, **ambito}))
    assert c.post(f"{C}/facultades", {"codigo": "Z", "nombre": "Z"},
                  format="json").status_code == 403
    assert c.put(f"{C}/facultades/{facultad.pk}", {"nombre": "Z"},
                 format="json").status_code == 403
    assert c.get("/api/v1/auditoria").status_code == 403
    assert Facultad.objects.get(pk=facultad.pk).nombre == "Facultad Ficticia"


def test_consulta_general_de_auditoria_con_filtros(
    cliente_admin: APIClient, admin: Usuario, facultad: Facultad  # noqa: F811
) -> None:
    cliente_admin.put(f"{C}/facultades/{facultad.pk}", {"nombre": "Renombrada"}, format="json")
    todos = cliente_admin.get("/api/v1/auditoria")
    assert todos.status_code == 200
    assert {"fecha_hora", "usuario", "rol_activo", "accion", "entidad", "resumen"} <= set(
        todos.json()[0])
    fechas = [r["fecha_hora"] for r in todos.json()]
    assert fechas == sorted(fechas, reverse=True)
    filtrados = cliente_admin.get("/api/v1/auditoria", {"accion": "catalogo_modificado",
                                                        "usuario": str(admin.pk)}).json()
    assert filtrados and all(r["accion"] == "CATALOGO_MODIFICADO" for r in filtrados)
    assert cliente_admin.get("/api/v1/auditoria", {"desde": "2000-01-01",
                                                   "hasta": "2000-01-02"}).json() == []
    mal = cliente_admin.get("/api/v1/auditoria", {"desde": "01/01/2026"})
    assert mal.status_code == 400 and "desde" in mal.json()["campos"]
    al_reves = cliente_admin.get("/api/v1/auditoria", {"desde": "2027-01-02",
                                                        "hasta": "2027-01-01"})
    assert al_reves.status_code == 400
    assert cliente_admin.get("/api/v1/auditoria", {"usuario": "x"}).status_code == 400
    consultas = RegistroAuditoria.objects.filter(accion="AUDITORIA_CONSULTADA")
    assert consultas.count() >= 3
    assert all("ip" not in str(r.resumen).lower() for r in consultas)
