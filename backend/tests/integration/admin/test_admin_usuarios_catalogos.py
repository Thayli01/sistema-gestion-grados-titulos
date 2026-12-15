"""Administración de usuarios y roles y consulta de catálogos (parte de usuarios de T078; primer
ciclo funcional, decisiones del 2026-12-13). Requiere PostgreSQL.

Cubre: solo ADMINISTRADOR accede (403 auditado para los demás roles; sin rol activo,
ROL_ACTIVO_REQUERIDO); alta con clave validada y guardada solo como hash, nunca devuelta ni
auditada; DNI y correo únicos; ámbito obligatorio por rol; fichas de estudiante y docente sin
verificar; asignación duplicada; revocación sin borrado, con rechazo inmediato del rol activo
revocado; protección de la última asignación ADMINISTRADOR, también ante revocaciones
simultáneas; acciones del rol activo en la sesión; auditoría con el rol activo y sin IP.
"""

import threading
from collections.abc import Callable
from typing import Any

import pytest
from django.db import connection
from rest_framework.test import APIClient

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.identidad.infraestructura.modelos import (
    AsignacionRol,
    Docente,
    Estudiante,
    Rol,
    Usuario,
)

pytestmark = pytest.mark.django_db
CLAVE = "Clave-de-prueba-123"
CLAVE_NUEVA = "Otra-clave-segura-456"
U = "/api/v1/admin/usuarios"


# --- Datos y ayudas ---------------------------------------------------------------------------

@pytest.fixture
def facultad(db: Any) -> Facultad:
    return Facultad.objects.create(codigo="FIC", nombre="Facultad Ficticia")


@pytest.fixture
def escuela(facultad: Facultad) -> EscuelaProfesional:
    return EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EPF", nombre="Escuela Ficticia"
    )


@pytest.fixture
def crear_usuario(db: Any) -> Callable[..., Usuario]:
    contador = iter(range(20_000_000, 99_999_999))

    def crear(*asignaciones: dict[str, Any]) -> Usuario:
        n = next(contador)
        usuario = Usuario.objects.create_user(
            dni=f"{n:08d}", correo=f"persona{n}@ejemplo.test", password=CLAVE,
            nombres="Persona", apellido_paterno="Ficticia", apellido_materno="Prueba",
        )
        for datos in asignaciones:
            AsignacionRol.objects.create(usuario=usuario, **datos)
        return usuario

    return crear


def cliente_de(usuario: Usuario) -> APIClient:
    """Cliente con sesión iniciada como el navegador (CSRF incluido)."""
    cliente = APIClient(enforce_csrf_checks=True)
    cliente.get("/api/v1/auth/sesion")
    token = cliente.cookies["csrftoken"].value
    respuesta = cliente.post(
        "/api/v1/auth/login", {"usuario": usuario.dni, "clave": CLAVE}, format="json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert respuesta.status_code == 200, respuesta.content
    cliente.credentials(HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)
    return cliente


@pytest.fixture
def admin(crear_usuario: Callable[..., Usuario]) -> Usuario:
    return crear_usuario({"rol": Rol.ADMINISTRADOR})


@pytest.fixture
def cliente_admin(admin: Usuario) -> APIClient:
    return cliente_de(admin)


def nuevo(**cambios: Any) -> dict[str, Any]:
    return {
        "dni": "31234567", "nombres": "Nueva", "apellido_paterno": "Persona",
        "apellido_materno": "Ficticia", "correo": "nueva@ejemplo.test", "clave": CLAVE_NUEVA,
        **cambios,
    }


def auditoria(accion: str) -> list[RegistroAuditoria]:
    return list(RegistroAuditoria.objects.filter(accion=accion).order_by("fecha_hora"))


# --- Acceso -----------------------------------------------------------------------------------

@pytest.mark.parametrize("rol", [r for r in Rol if r is not Rol.ADMINISTRADOR])
def test_solo_administrador_accede_y_el_rechazo_se_audita(
    rol: Rol, crear_usuario: Callable[..., Usuario], facultad: Facultad,
    escuela: EscuelaProfesional,
) -> None:
    ambito: dict[str, Any] = {}
    if rol in (Rol.DECANO, Rol.MESA_PARTES, Rol.PERSONAL_ADMINISTRATIVO,
               Rol.COMISION_DICTAMINADORA):
        ambito = {"facultad": facultad}
    elif rol in (Rol.DIRECTOR_ESCUELA, Rol.ESTUDIANTE):
        ambito = {"escuela": escuela}
    cliente = cliente_de(crear_usuario({"rol": rol, **ambito}))
    for respuesta in (
        cliente.get(U),
        cliente.post(U, nuevo(), format="json"),
        cliente.get("/api/v1/admin/catalogos/facultades"),
    ):
        assert respuesta.status_code == 403
        assert respuesta.json()["codigo"] == "ACCESO_DENEGADO"
    denegados = auditoria("ACCESO_DENEGADO")
    assert [r.resumen["accion_solicitada"] for r in denegados] == [
        "ADMINISTRAR_USUARIOS", "ADMINISTRAR_USUARIOS", "ADMINISTRAR_CATALOGOS",
    ]
    assert all(r.rol_activo == rol.value for r in denegados)
    assert not Usuario.objects.filter(dni="31234567").exists()


def test_sin_sesion_401_y_sin_rol_activo_403(
    crear_usuario: Callable[..., Usuario], facultad: Facultad
) -> None:
    assert APIClient().get(U).status_code == 401
    doble = crear_usuario(
        {"rol": Rol.ADMINISTRADOR}, {"rol": Rol.DECANO, "facultad": facultad}
    )
    respuesta = cliente_de(doble).get(U)
    assert respuesta.status_code == 403
    assert respuesta.json()["codigo"] == "ROL_ACTIVO_REQUERIDO"


def test_la_sesion_expone_las_acciones_del_rol_activo(
    crear_usuario: Callable[..., Usuario], facultad: Facultad
) -> None:
    persona = crear_usuario(
        {"rol": Rol.MESA_PARTES, "facultad": facultad},
        {"rol": Rol.PERSONAL_ADMINISTRATIVO, "facultad": facultad},
    )
    cliente = cliente_de(persona)
    sesion = cliente.get("/api/v1/auth/sesion").json()
    assert sesion["rol_activo"] is None and sesion["acciones"] == []
    assert {a["facultad_nombre"] for a in sesion["asignaciones"]} == {"Facultad Ficticia"}
    mesa = next(a for a in sesion["asignaciones"] if a["rol"] == "MESA_PARTES")
    sesion = cliente.put("/api/v1/auth/rol-activo", {"asignacion_id": mesa["id"]},
                         format="json").json()
    assert sesion["acciones"] == ["CONSULTAR_EXPEDIENTE", "REGISTRAR_RECEPCION_FISICA"]
    assert sesion["rol_activo"]["vigente"] is True


# --- Alta de usuarios -------------------------------------------------------------------------

def test_crear_usuario_guarda_solo_el_hash_y_no_devuelve_ni_audita_la_clave(
    cliente_admin: APIClient, admin: Usuario
) -> None:
    respuesta = cliente_admin.post(U, nuevo(), format="json")
    assert respuesta.status_code == 201, respuesta.content
    cuerpo = respuesta.json()
    assert "clave" not in cuerpo and CLAVE_NUEVA not in respuesta.content.decode()
    assert cuerpo["asignaciones"] == [] and cuerpo["activo"] is True
    creado = Usuario.objects.get(dni="31234567")
    assert creado.password != CLAVE_NUEVA and creado.check_password(CLAVE_NUEVA)
    [registro] = auditoria("USUARIO_CREADO")
    assert registro.usuario_id == admin.pk and registro.rol_activo == "ADMINISTRADOR"
    assert registro.entidad_id == str(creado.pk)
    texto = str(registro.resumen)
    assert CLAVE_NUEVA not in texto and "31234567" not in texto
    # El usuario nuevo inicia sesión con su clave inicial.
    sesion = APIClient(enforce_csrf_checks=True)
    sesion.get("/api/v1/auth/sesion")
    assert sesion.post(
        "/api/v1/auth/login", {"usuario": "nueva@ejemplo.test", "clave": CLAVE_NUEVA},
        format="json", HTTP_X_CSRFTOKEN=sesion.cookies["csrftoken"].value,
    ).status_code == 200


@pytest.mark.parametrize(
    ("cambios", "campo"),
    [
        ({"dni": "1234567"}, "dni"),
        ({"dni": "1234567a"}, "dni"),
        ({"correo": "no-es-correo"}, "correo"),
        ({"nombres": "   "}, "nombres"),
        ({"clave": "123"}, "clave"),
        ({"clave": "nueva@ejemplo.test"}, "clave"),
    ],
)
def test_crear_usuario_valida_los_campos(
    cliente_admin: APIClient, cambios: dict[str, str], campo: str
) -> None:
    respuesta = cliente_admin.post(U, nuevo(**cambios), format="json")
    assert respuesta.status_code == 400
    assert respuesta.json()["codigo"] == "DATOS_INVALIDOS"
    assert campo in respuesta.json()["campos"]
    assert not auditoria("USUARIO_CREADO")


def test_dni_y_correo_son_unicos_sin_distinguir_mayusculas(cliente_admin: APIClient) -> None:
    assert cliente_admin.post(U, nuevo(), format="json").status_code == 201
    respuesta = cliente_admin.post(
        U, nuevo(correo="NUEVA@Ejemplo.TEST"), format="json"
    )
    assert respuesta.status_code == 400
    assert set(respuesta.json()["campos"]) == {"dni", "correo"}


def test_listar_busca_y_pagina(
    cliente_admin: APIClient, crear_usuario: Callable[..., Usuario]
) -> None:
    creados = [crear_usuario() for _ in range(22)]
    primera = cliente_admin.get(U).json()
    assert primera["total"] == 23 and len(primera["resultados"]) == 20
    assert len(cliente_admin.get(U, {"pagina": 2}).json()["resultados"]) == 3
    assert cliente_admin.get(U, {"pagina": 3}).json()["resultados"] == []
    assert cliente_admin.get(U, {"pagina": 0}).status_code == 400
    buscado = cliente_admin.get(U, {"buscar": creados[5].dni}).json()
    assert [u["id"] for u in buscado["resultados"]] == [str(creados[5].pk)]
    assert cliente_admin.get(U, {"buscar": "ficticia prueba"}).json()["total"] == 23
    assert cliente_admin.get(U, {"buscar": "inexistente"}).json() == {
        "total": 0, "resultados": [],
    }


def test_listar_hace_un_numero_fijo_de_consultas(
    cliente_admin: APIClient, crear_usuario: Callable[..., Usuario], facultad: Facultad,
    django_assert_max_num_queries: Any,
) -> None:
    for _ in range(15):
        crear_usuario({"rol": Rol.DECANO, "facultad": facultad})
    with django_assert_max_num_queries(12):
        assert cliente_admin.get(U).status_code == 200


# --- Asignación de roles ----------------------------------------------------------------------

def roles(usuario: Usuario) -> str:
    return f"{U}/{usuario.pk}/roles"


@pytest.mark.parametrize(
    ("cuerpo", "campo"),
    [
        ({"rol": "DECANO"}, "facultad_id"),
        ({"rol": "MESA_PARTES"}, "facultad_id"),
        ({"rol": "DIRECTOR_ESCUELA"}, "escuela_id"),
        ({"rol": "ESTUDIANTE", "codigo_estudiante": "E-1"}, "escuela_id"),
        ({"rol": "ADMINISTRADOR", "facultad_id": "FAC"}, "facultad_id"),
        ({"rol": "UNIDAD_CGT", "escuela_id": "ESC"}, "escuela_id"),
        ({"rol": "DECANO", "facultad_id": "FAC", "escuela_id": "ESC"}, "escuela_id"),
        ({"rol": "ASESOR"}, "facultad_id"),
        ({"rol": "DECANO", "facultad_id": 999_999}, "facultad_id"),
        ({"rol": "DECANO", "facultad_id": "FAC", "codigo_estudiante": "X"},
         "codigo_estudiante"),
        ({"rol": "ESTUDIANTE", "escuela_id": "ESC"}, "codigo_estudiante"),
        ({"rol": "ESTUDIANTE", "escuela_id": "ESC", "codigo_estudiante": "con espacio"},
         "codigo_estudiante"),
        ({"rol": "NO_EXISTE"}, "rol"),
    ],
)
def test_el_ambito_es_obligatorio_segun_el_rol(
    cliente_admin: APIClient, crear_usuario: Callable[..., Usuario], facultad: Facultad,
    escuela: EscuelaProfesional, cuerpo: dict[str, Any], campo: str,
) -> None:
    reemplazos = {"FAC": facultad.pk, "ESC": escuela.pk}
    cuerpo = {k: reemplazos.get(v, v) if isinstance(v, str) else v for k, v in cuerpo.items()}
    destino = crear_usuario()
    respuesta = cliente_admin.post(roles(destino), cuerpo, format="json")
    assert respuesta.status_code == 400, respuesta.content
    assert campo in respuesta.json()["campos"]
    assert not destino.asignaciones.exists()
    assert not Estudiante.objects.exists() and not Docente.objects.exists()


def test_asigna_roles_con_su_ambito_y_audita(
    cliente_admin: APIClient, admin: Usuario, crear_usuario: Callable[..., Usuario],
    facultad: Facultad,
) -> None:
    destino = crear_usuario()
    for rol in ("MESA_PARTES", "PERSONAL_ADMINISTRATIVO"):
        respuesta = cliente_admin.post(
            roles(destino), {"rol": rol, "facultad_id": facultad.pk}, format="json"
        )
        assert respuesta.status_code == 201, respuesta.content
        assert respuesta.json()["facultad_nombre"] == "Facultad Ficticia"
        assert respuesta.json()["vigente"] is True
    assert destino.asignaciones.filter(vigente=True).count() == 2  # FR-026b
    registros = auditoria("ROL_ASIGNADO")
    assert [r.resumen["rol"] for r in registros] == ["MESA_PARTES", "PERSONAL_ADMINISTRATIVO"]
    assert all(r.usuario_id == admin.pk and r.rol_activo == "ADMINISTRADOR" for r in registros)
    assert all(r.resumen["usuario_asignado"] == str(destino.pk) for r in registros)


def test_la_asignacion_duplicada_responde_409(
    cliente_admin: APIClient, crear_usuario: Callable[..., Usuario], facultad: Facultad
) -> None:
    destino = crear_usuario({"rol": Rol.DECANO, "facultad": facultad})
    respuesta = cliente_admin.post(
        roles(destino), {"rol": "DECANO", "facultad_id": facultad.pk}, format="json"
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ASIGNACION_DUPLICADA"


def test_usuario_inexistente_responde_404(cliente_admin: APIClient) -> None:
    respuesta = cliente_admin.post(
        f"{U}/00000000-0000-0000-0000-000000000000/roles", {"rol": "UNIDAD_CGT"},
        format="json",
    )
    assert respuesta.status_code == 404


def test_estudiante_y_docente_registran_su_ficha_sin_verificar(
    cliente_admin: APIClient, crear_usuario: Callable[..., Usuario], facultad: Facultad,
    escuela: EscuelaProfesional,
) -> None:
    alumno, docente = crear_usuario(), crear_usuario()
    assert cliente_admin.post(
        roles(alumno),
        {"rol": "ESTUDIANTE", "escuela_id": escuela.pk, "codigo_estudiante": "2020-001"},
        format="json",
    ).status_code == 201
    assert Estudiante.objects.get(usuario=alumno).codigo == "2020-001"
    for rol in ("ASESOR", "JURADO"):
        respuesta = cliente_admin.post(
            roles(docente), {"rol": rol, "facultad_id": facultad.pk}, format="json"
        )
        assert respuesta.status_code == 201, respuesta.content
        assert respuesta.json()["facultad"] is None  # ASESOR y JURADO no tienen ámbito fijo
    assert Docente.objects.get(usuario=docente).facultad == facultad

    lista = {u["id"]: u for u in cliente_admin.get(U).json()["resultados"]}
    assert lista[str(alumno.pk)]["ficha_estudiante"] == {
        "codigo": "2020-001", "escuela": str(escuela.pk), "escuela_nombre": "Escuela Ficticia",
        "verificada": False,
    }
    assert lista[str(docente.pk)]["ficha_docente"]["verificada"] is False
    registro = auditoria("ROL_ASIGNADO")[0]
    assert registro.resumen["ficha_registrada"] == "ESTUDIANTE"
    assert registro.resumen["ficha_verificada"] is False

    # El código es único y una segunda ficha no puede cambiar la escuela.
    otro = crear_usuario()
    respuesta = cliente_admin.post(
        roles(otro),
        {"rol": "ESTUDIANTE", "escuela_id": escuela.pk, "codigo_estudiante": "2020-001"},
        format="json",
    )
    assert respuesta.status_code == 400 and "codigo_estudiante" in respuesta.json()["campos"]
    otra_escuela = EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EP2", nombre="Otra Escuela Ficticia"
    )
    AsignacionRol.objects.filter(usuario=alumno).update(vigente=False)
    respuesta = cliente_admin.post(
        roles(alumno), {"rol": "ESTUDIANTE", "escuela_id": otra_escuela.pk}, format="json"
    )
    assert respuesta.status_code == 400 and "escuela_id" in respuesta.json()["campos"]


# --- Revocación -------------------------------------------------------------------------------

def revocar(asignacion: AsignacionRol) -> str:
    return f"/api/v1/admin/asignaciones-rol/{asignacion.pk}/revocar"


def test_revocar_no_borra_y_la_siguiente_solicitud_de_esa_sesion_se_rechaza(
    cliente_admin: APIClient, crear_usuario: Callable[..., Usuario], facultad: Facultad
) -> None:
    decano = crear_usuario({"rol": Rol.DECANO, "facultad": facultad})
    sesion_decano = cliente_de(decano)
    assert sesion_decano.get("/api/v1/expedientes").status_code == 200
    asignacion = decano.asignaciones.get()

    respuesta = cliente_admin.post(revocar(asignacion))
    assert respuesta.status_code == 200 and respuesta.json()["vigente"] is False
    asignacion.refresh_from_db()
    assert asignacion.vigente is False  # sigue existiendo

    rechazo = sesion_decano.get("/api/v1/expedientes")
    assert rechazo.status_code == 403
    assert rechazo.json()["codigo"] == "ROL_ACTIVO_REQUERIDO"
    assert sesion_decano.get("/api/v1/auth/sesion").json()["acciones"] == []

    otra_vez = cliente_admin.post(revocar(asignacion))
    assert otra_vez.status_code == 409
    assert otra_vez.json()["codigo"] == "ASIGNACION_NO_VIGENTE"
    [registro] = auditoria("ROL_REVOCADO")
    assert registro.resumen == {
        "usuario_asignado": str(decano.pk), "rol": "DECANO", "autorrevocacion": False,
    }
    assert cliente_admin.post(
        "/api/v1/admin/asignaciones-rol/00000000-0000-0000-0000-000000000000/revocar"
    ).status_code == 404


def test_no_se_revoca_la_ultima_asignacion_de_administrador(
    cliente_admin: APIClient, admin: Usuario, crear_usuario: Callable[..., Usuario]
) -> None:
    propia = admin.asignaciones.get()
    respuesta = cliente_admin.post(revocar(propia))
    assert respuesta.status_code == 409
    assert respuesta.json()["codigo"] == "ULTIMO_ADMINISTRADOR"
    propia.refresh_from_db()
    assert propia.vigente is True

    # Un administrador inactivo no cuenta como otro administrador.
    inactivo = crear_usuario({"rol": Rol.ADMINISTRADOR})
    Usuario.objects.filter(pk=inactivo.pk).update(activo=False)
    assert cliente_admin.post(revocar(propia)).status_code == 409

    # Con otro administrador activo, la autorrevocación procede y se audita como tal.
    crear_usuario({"rol": Rol.ADMINISTRADOR})
    assert cliente_admin.post(revocar(propia)).status_code == 200
    [registro] = auditoria("ROL_REVOCADO")
    assert registro.resumen["autorrevocacion"] is True
    # La sesión del administrador que se revocó pierde el rol activo.
    assert cliente_admin.get(U).status_code == 403


@pytest.mark.django_db(transaction=True)
def test_dos_revocaciones_simultaneas_no_dejan_el_sistema_sin_administrador(
    crear_usuario: Callable[..., Usuario],
) -> None:
    from modulos.identidad.api.administracion import _caso
    from modulos.identidad.aplicacion.administracion import RevocarRol
    from modulos.identidad.infraestructura.sesion import RepositorioAsignacionesOrm

    uno = crear_usuario({"rol": Rol.ADMINISTRADOR})
    dos = crear_usuario({"rol": Rol.ADMINISTRADOR})
    actores = [RepositorioAsignacionesOrm().vigentes_de(u.pk)[0] for u in (uno, dos)]
    barrera = threading.Barrier(2)
    resultados: list[str] = []

    def revocar_propia(actor: Any) -> None:
        try:
            barrera.wait()
            _caso(RevocarRol).ejecutar(actor, actor.id)
            resultados.append("OK")
        except Exception as error:  # noqa: BLE001
            resultados.append(getattr(error, "codigo", repr(error)))
        finally:
            connection.close()

    hilos = [threading.Thread(target=revocar_propia, args=(a,)) for a in actores]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()
    assert sorted(resultados) == ["OK", "ULTIMO_ADMINISTRADOR"]
    assert AsignacionRol.objects.filter(rol=Rol.ADMINISTRADOR, vigente=True).count() == 1


# --- Catálogos (lectura) ----------------------------------------------------------------------

def test_catalogos_de_lectura_para_los_formularios(
    cliente_admin: APIClient, escuela: EscuelaProfesional
) -> None:
    facultades = cliente_admin.get("/api/v1/admin/catalogos/facultades").json()
    assert [f["nombre"] for f in facultades] == ["Facultad Ficticia"]
    escuelas = cliente_admin.get("/api/v1/admin/catalogos/escuelas").json()
    assert escuelas[0]["facultad"] == str(escuela.facultad_id)
    for catalogo in ("requisitos", "plazos", "dias-no-laborables"):
        assert cliente_admin.get(f"/api/v1/admin/catalogos/{catalogo}").status_code == 200
    assert cliente_admin.get("/api/v1/admin/catalogos/otro").status_code == 404
