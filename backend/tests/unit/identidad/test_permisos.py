"""Mapa de permisos y ámbito (T015; FR-004, FR-026a; research R4). Sin base de datos."""

import uuid

import pytest

from modulos.compartido.dominio.errores import AccesoDenegado
from modulos.identidad.dominio.permisos import (
    ACCIONES_POR_ROL,
    Accion,
    AmbitoExpediente,
    Asignacion,
    Rol,
    exigir,
    puede,
)

FAC_A, FAC_B = 1, 2
ESC_A, ESC_B = 10, 20
USUARIO = uuid.uuid4()


def asignacion(rol: Rol, *, facultad=None, escuela=None, vigente=True) -> Asignacion:
    return Asignacion(uuid.uuid4(), USUARIO, rol, facultad, escuela, vigente)


def expediente(**designados) -> AmbitoExpediente:
    return AmbitoExpediente(facultad_id=FAC_A, escuela_id=ESC_A, **designados)


def test_todos_los_roles_tienen_acciones() -> None:
    assert set(ACCIONES_POR_ROL) == set(Rol)


def test_los_roles_del_dominio_coinciden_con_los_del_modelo() -> None:
    from modulos.identidad.infraestructura.modelos import Rol as RolModelo

    assert {r.value for r in Rol} == set(RolModelo.values)


def test_registrar_recepcion_fisica_solo_mesa_de_partes() -> None:
    con_permiso = {r for r in Rol if Accion.REGISTRAR_RECEPCION_FISICA in ACCIONES_POR_ROL[r]}
    assert con_permiso == {Rol.MESA_PARTES}


def test_personal_administrativo_no_registra_recepciones() -> None:
    personal = asignacion(Rol.PERSONAL_ADMINISTRATIVO, facultad=FAC_A)
    assert not puede(personal, Accion.REGISTRAR_RECEPCION_FISICA, expediente())
    with pytest.raises(AccesoDenegado):
        exigir(personal, Accion.REGISTRAR_RECEPCION_FISICA, expediente())


def test_mesa_de_partes_no_hace_acciones_del_personal_administrativo() -> None:
    mesa = asignacion(Rol.MESA_PARTES, facultad=FAC_A)
    for accion in (Accion.REVISAR_DOCUMENTACION, Accion.REGISTRAR_OBSERVACION,
                   Accion.REGISTRAR_DECISION, Accion.TRANSITAR_ETAPA):
        assert not puede(mesa, accion, expediente())
    assert puede(mesa, Accion.REGISTRAR_RECEPCION_FISICA, expediente())


def test_revisar_documentacion_solo_personal_administrativo() -> None:
    con_permiso = {r for r in Rol if Accion.REVISAR_DOCUMENTACION in ACCIONES_POR_ROL[r]}
    assert con_permiso == {Rol.PERSONAL_ADMINISTRATIVO}


@pytest.mark.parametrize(
    "rol", [Rol.DECANO, Rol.MESA_PARTES, Rol.PERSONAL_ADMINISTRATIVO, Rol.COMISION_DICTAMINADORA]
)
def test_ambito_por_facultad(rol: Rol) -> None:
    assert puede(asignacion(rol, facultad=FAC_A), Accion.CONSULTAR_EXPEDIENTE, expediente())
    assert not puede(asignacion(rol, facultad=FAC_B), Accion.CONSULTAR_EXPEDIENTE, expediente())


def test_ambito_por_escuela() -> None:
    director = Rol.DIRECTOR_ESCUELA
    assert puede(asignacion(director, escuela=ESC_A), Accion.CONSULTAR_EXPEDIENTE, expediente())
    assert not puede(asignacion(director, escuela=ESC_B), Accion.CONSULTAR_EXPEDIENTE,
                     expediente())


@pytest.mark.parametrize("rol", [Rol.ADMINISTRADOR, Rol.UNIDAD_CGT])
def test_ambito_institucional(rol: Rol) -> None:
    otro = AmbitoExpediente(facultad_id=FAC_B, escuela_id=ESC_B)
    assert puede(asignacion(rol), Accion.CONSULTAR_EXPEDIENTE, otro)


@pytest.mark.parametrize(("rol", "campo"), [(Rol.ASESOR, "asesores"), (Rol.JURADO, "jurados")])
def test_asesor_y_jurado_solo_donde_estan_designados(rol: Rol, campo: str) -> None:
    designado = asignacion(rol)
    assert puede(designado, Accion.CONSULTAR_EXPEDIENTE, expediente(**{campo: {USUARIO}}))
    assert not puede(designado, Accion.CONSULTAR_EXPEDIENTE, expediente())
    assert not puede(designado, Accion.CONSULTAR_EXPEDIENTE,
                     expediente(**{campo: {uuid.uuid4()}}))


def test_asesor_designado_no_es_jurado() -> None:
    assert not puede(asignacion(Rol.JURADO), Accion.REGISTRAR_DECISION,
                     expediente(asesores={USUARIO}))


def test_estudiante_solo_sus_expedientes() -> None:
    estudiante = asignacion(Rol.ESTUDIANTE, escuela=ESC_A)
    assert puede(estudiante, Accion.ENVIAR_EXPEDIENTE, expediente(integrantes={USUARIO}))
    assert not puede(estudiante, Accion.CONSULTAR_EXPEDIENTE, expediente())
    assert not puede(estudiante, Accion.REGISTRAR_DECISION, expediente(integrantes={USUARIO}))


def test_asignacion_no_vigente_no_tiene_permisos() -> None:
    assert not puede(asignacion(Rol.ADMINISTRADOR, vigente=False), Accion.ADMINISTRAR_CATALOGOS)


def test_administracion_solo_administrador() -> None:
    for accion in (Accion.ADMINISTRAR_CATALOGOS, Accion.ADMINISTRAR_USUARIOS,
                   Accion.CONSULTAR_AUDITORIA):
        assert {r for r in Rol if accion in ACCIONES_POR_ROL[r]} == {Rol.ADMINISTRADOR}


def test_ambito_por_facultad_sin_facultad_asignada_no_accede() -> None:
    assert not puede(asignacion(Rol.DECANO), Accion.CONSULTAR_EXPEDIENTE, expediente())


# --- T180: registro documental de decisiones por Personal administrativo (2026-12-12) ---------

def test_personal_administrativo_registra_decisiones_en_su_facultad() -> None:
    personal = asignacion(Rol.PERSONAL_ADMINISTRATIVO, facultad=FAC_A)
    assert puede(personal, Accion.REGISTRAR_DECISION, expediente())
    otra_facultad = asignacion(Rol.PERSONAL_ADMINISTRATIVO, facultad=FAC_B)
    assert not puede(otra_facultad, Accion.REGISTRAR_DECISION, expediente())


def test_personal_administrativo_sigue_sin_registrar_recepciones() -> None:
    personal = asignacion(Rol.PERSONAL_ADMINISTRATIVO, facultad=FAC_A)
    assert not puede(personal, Accion.REGISTRAR_RECEPCION_FISICA, expediente())


def test_registrar_decision_no_cambia_otros_permisos() -> None:
    """Solo se añadió REGISTRAR_DECISION a PERSONAL_ADMINISTRATIVO; el resto queda como en F2."""
    assert ACCIONES_POR_ROL[Rol.PERSONAL_ADMINISTRATIVO] == {
        Accion.CONSULTAR_EXPEDIENTE, Accion.REVISAR_DOCUMENTACION, Accion.REGISTRAR_OBSERVACION,
        Accion.REGISTRAR_DECISION, Accion.TRANSITAR_ETAPA,
    }
    con_decision = {r for r in Rol if Accion.REGISTRAR_DECISION in ACCIONES_POR_ROL[r]}
    assert con_decision == {
        Rol.DIRECTOR_ESCUELA, Rol.COMISION_DICTAMINADORA, Rol.DECANO, Rol.ASESOR, Rol.JURADO,
        Rol.UNIDAD_CGT, Rol.PERSONAL_ADMINISTRATIVO,
    }
    assert ACCIONES_POR_ROL[Rol.MESA_PARTES] == {
        Accion.CONSULTAR_EXPEDIENTE, Accion.REGISTRAR_RECEPCION_FISICA,
    }
