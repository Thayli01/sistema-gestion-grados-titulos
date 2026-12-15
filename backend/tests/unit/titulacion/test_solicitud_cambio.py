"""Solicitudes de cambio de asesor o de miembro del jurado (T092; FR-022; Art. 18, 33).

El cambio solo se aplica con la decisión RESOLUCION_CAMBIO y el `solicitud_cambio_id` de una
solicitud PENDIENTE del mismo expediente; sin él, SOLICITUD_CAMBIO_REQUERIDA; ningún otro tipo de
decisión admite ese campo (el núcleo responde CAMPO_NO_ADMITIDO); una solicitud ya resuelta o de
otro expediente no se acepta. Registrar la solicitud no cambia el asesor ni el jurado.
"""

from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    ReglaNegocioViolada,
    TransicionNoPermitida,
)
from modulos.identidad.dominio.permisos import Rol
from modulos.titulacion.aplicacion.gestion import ResolucionCambio, SolicitarCambio
from modulos.titulacion.infraestructura.registro import (
    RESOLUCION_CAMBIO,
    ManejadorAprobacionSustentacion,
    ManejadorNominacion,
    ManejadorResolucionCambio,
    definicion_titulacion,
)
from tests.unit.titulacion.falsos_gestion import (
    ASESOR,
    CONTRATADO,
    DECANO,
    JURADO2,
    NUEVO,
    TESISTA1,
    TESISTA2,
    PersonalFalso,
    Registro,
    RepoFalso,
    actor,
)

JUSTIFICACION = "Incomprensiones reiteradas con el miembro revisor."


def solicitar(repo: RepoFalso, registro: Registro) -> SolicitarCambio:
    return SolicitarCambio(repo, registro.ahora, registro.auditar, registro.notificar)


def resolucion(repo: RepoFalso, registro: Registro) -> ResolucionCambio:
    return ResolucionCambio(repo, PersonalFalso(), registro.ahora, registro.notificar)


def miembro(repo: RepoFalso, docente: Any) -> Any:
    return next(m for m in repo.miembros if m.docente_id == docente)


def test_solicitar_solo_registra_y_notifica_al_decano() -> None:
    repo, registro = RepoFalso(), Registro()
    hecha = solicitar(repo, registro).ejecutar(
        actor(TESISTA1, Rol.ESTUDIANTE), repo.expediente_id, "MIEMBRO_JURADO",
        miembro(repo, JURADO2).id, JUSTIFICACION,
    )
    assert hecha.estado == "PENDIENTE"
    assert repo.mutaciones == [("crear_solicitud", "MIEMBRO_JURADO")]  # nada más cambia
    assert [a for a, _ in registro.auditoria] == ["SOLICITUD_CAMBIO_REGISTRADA"]
    destinatarios, tipo, _ = registro.notificaciones[0]
    assert tipo == "SOLICITUD_CAMBIO"
    assert {DECANO, TESISTA2, ASESOR} <= set(destinatarios) and TESISTA1 not in destinatarios


@pytest.mark.parametrize(
    ("usuario", "rol", "tipo", "error"),
    [
        (ASESOR, Rol.ASESOR, "MIEMBRO_JURADO", AccesoDenegado),  # Art. 18: lo pide el tesista
        (DECANO, Rol.DECANO, "ASESOR", AccesoDenegado),
        (TESISTA1, Rol.ESTUDIANTE, "OTRO", ReglaNegocioViolada),
    ],
)
def test_quien_y_que_se_puede_solicitar(usuario: Any, rol: Rol, tipo: str, error: type) -> None:
    repo = RepoFalso()
    with pytest.raises(error):
        solicitar(repo, Registro()).ejecutar(
            actor(usuario, rol), repo.expediente_id, tipo, miembro(repo, JURADO2).id,
            JUSTIFICACION,
        )
    assert repo.mutaciones == []


def test_el_asesor_puede_renunciar() -> None:
    repo = RepoFalso()
    hecha = solicitar(repo, Registro()).ejecutar(
        actor(ASESOR, Rol.ASESOR), repo.expediente_id, "ASESOR", None, "Renuncio por carga.....",
    )
    assert hecha.tipo == "ASESOR" and hecha.miembro_id is None


@pytest.mark.parametrize("estado", ["BORRADOR", "EN_TRAMITE_TITULO", "CONCLUIDO"])
def test_fuera_de_fase_no_se_admite(estado: str) -> None:
    repo = RepoFalso(estado=estado)
    with pytest.raises(TransicionNoPermitida):
        solicitar(repo, Registro()).ejecutar(
            actor(TESISTA1, Rol.ESTUDIANTE), repo.expediente_id, "ASESOR", None, JUSTIFICACION
        )


def test_justificacion_corta_duplicada_y_miembro_asesor() -> None:
    repo = RepoFalso()
    caso = solicitar(repo, Registro())
    a = actor(TESISTA1, Rol.ESTUDIANTE)
    with pytest.raises(ReglaNegocioViolada):
        caso.ejecutar(a, repo.expediente_id, "ASESOR", None, "corta")
    with pytest.raises(ReglaNegocioViolada):  # el asesor se cambia con la solicitud de asesor
        caso.ejecutar(a, repo.expediente_id, "MIEMBRO_JURADO", miembro(repo, ASESOR).id,
                      JUSTIFICACION)
    caso.ejecutar(a, repo.expediente_id, "ASESOR", None, JUSTIFICACION)
    with pytest.raises(Conflicto) as duplicada:
        caso.ejecutar(a, repo.expediente_id, "ASESOR", None, JUSTIFICACION)
    assert duplicada.value.codigo == "SOLICITUD_CAMBIO_DUPLICADA"


def _pendiente(repo: RepoFalso, tipo: str = "MIEMBRO_JURADO") -> Any:
    destino = miembro(repo, JURADO2).id if tipo == "MIEMBRO_JURADO" else None
    return solicitar(repo, Registro()).ejecutar(
        actor(TESISTA1, Rol.ESTUDIANTE), repo.expediente_id, tipo, destino, JUSTIFICACION
    )


def test_favorable_reemplaza_al_miembro_solo_al_aplicar() -> None:
    repo, registro = RepoFalso(), Registro()
    solicitud = _pendiente(repo)
    caso = resolucion(repo, registro)
    cambio = caso.validar(repo.expediente_id, "FAVORABLE",
                          {"solicitud_cambio_id": solicitud.id, "nuevo_docente_id": NUEVO})
    assert ("reemplazar_miembro", (miembro(repo, JURADO2).id, NUEVO)) not in repo.mutaciones
    decision = uuid4()
    caso.aplicar(actor(DECANO, Rol.DECANO), repo.expediente_id, cambio, "FAVORABLE",
                 repo.emitido(), decision)
    nombres = [m for m, _ in repo.mutaciones]
    assert nombres == ["crear_solicitud", "reemplazar_miembro", "resolver_solicitud"]
    assert repo.mutaciones[-1][1] == ("RESUELTA_FAVORABLE", decision, NUEVO)
    destinatarios = registro.notificaciones[-1][0]
    assert {TESISTA1, JURADO2, NUEVO} <= set(destinatarios)


def test_desfavorable_no_cambia_nada() -> None:
    repo = RepoFalso()
    solicitud = _pendiente(repo, "ASESOR")
    caso = resolucion(repo, Registro())
    cambio = caso.validar(repo.expediente_id, "DESFAVORABLE", {"solicitud_cambio_id": solicitud.id})
    caso.aplicar(actor(DECANO, Rol.DECANO), repo.expediente_id, cambio, "DESFAVORABLE",
                 repo.emitido(), uuid4())
    assert [m for m, _ in repo.mutaciones] == ["crear_solicitud", "resolver_solicitud"]
    assert repo.asesor == ASESOR


def test_solicitud_resuelta_de_otro_expediente_o_sin_docente() -> None:
    repo = RepoFalso()
    solicitud = _pendiente(repo)
    caso = resolucion(repo, Registro())
    with pytest.raises(ReglaNegocioViolada):  # de otro expediente
        caso.validar(uuid4(), "FAVORABLE", {"solicitud_cambio_id": solicitud.id})
    with pytest.raises(ReglaNegocioViolada):  # inexistente
        caso.validar(repo.expediente_id, "FAVORABLE", {"solicitud_cambio_id": uuid4()})
    with pytest.raises(ReglaNegocioViolada):  # favorable sin el docente designado
        caso.validar(repo.expediente_id, "FAVORABLE", {"solicitud_cambio_id": solicitud.id})
    cambio = caso.validar(repo.expediente_id, "DESFAVORABLE",
                          {"solicitud_cambio_id": solicitud.id})
    caso.aplicar(actor(DECANO, Rol.DECANO), repo.expediente_id, cambio, "DESFAVORABLE",
                 repo.emitido(), uuid4())
    with pytest.raises(Conflicto) as resuelta:
        caso.validar(repo.expediente_id, "DESFAVORABLE", {"solicitud_cambio_id": solicitud.id})
    assert resuelta.value.codigo == "SOLICITUD_CAMBIO_RESUELTA"


def test_reglas_del_docente_designado() -> None:
    repo = RepoFalso()
    asesor = _pendiente(repo, "ASESOR")
    caso = resolucion(repo, Registro())
    with pytest.raises(ReglaNegocioViolada) as sin_perfil:  # Art. 15 b, 32
        caso.validar(repo.expediente_id, "FAVORABLE",
                     {"solicitud_cambio_id": asesor.id, "nuevo_docente_id": CONTRATADO})
    assert sin_perfil.value.codigo == "ASESOR_NO_CUMPLE_PERFIL"
    jurado = _pendiente(repo)
    with pytest.raises(ReglaNegocioViolada) as contratado:  # Art. 20
        caso.validar(repo.expediente_id, "FAVORABLE",
                     {"solicitud_cambio_id": jurado.id, "nuevo_docente_id": CONTRATADO})
    assert contratado.value.codigo == "JUSTIFICACION_CONTRATADOS_REQUERIDA"
    caso.validar(repo.expediente_id, "FAVORABLE", {
        "solicitud_cambio_id": jurado.id, "nuevo_docente_id": CONTRATADO,
        "justificacion_contratados": "Especialidad del tema.",
    })


def test_manejador_exige_solicitud_y_solo_el_admite_el_campo() -> None:
    contexto: Any = SimpleNamespace(expediente=SimpleNamespace(id=uuid4()), resultado="FAVORABLE")
    with pytest.raises(ReglaNegocioViolada) as sin_solicitud:
        ManejadorResolucionCambio().validar(contexto, {})
    assert sin_solicitud.value.codigo == "SOLICITUD_CAMBIO_REQUERIDA"
    assert "solicitud_cambio_id" in ManejadorResolucionCambio.campos_adicionales
    # Los demás manejadores no lo declaran: el núcleo responde CAMPO_NO_ADMITIDO.
    for otro in (ManejadorNominacion, ManejadorAprobacionSustentacion):
        assert "solicitud_cambio_id" not in otro.campos_adicionales


def test_resolucion_cambio_sin_transicion_y_en_fases_en_curso() -> None:
    definicion = definicion_titulacion()
    reglas = {r.maquina: r for r in definicion.decisiones if r.tipo == RESOLUCION_CAMBIO}
    assert set(reglas) == {"PROYECTO", "EJECUCION", "SUSTENTACION"}
    for clave, regla in reglas.items():
        maquina = definicion.subprocesos[clave]
        assert RESOLUCION_CAMBIO not in maquina.tipos_decision()  # no cambia el estado
        assert "BORRADOR" not in regla.estados
        assert not any(maquina.es_final(e) for e in regla.estados)
        assert regla.roles == frozenset({"DECANO", "PERSONAL_ADMINISTRATIVO"})
        assert regla.requiere_manejador
