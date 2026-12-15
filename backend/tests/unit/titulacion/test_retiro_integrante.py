"""Retiro de un integrante de una tesis grupal (T093; spec, casos límite; Art. 23).

Lo registra un integrante (ESTUDIANTE) o el Personal administrativo de la facultad; registrar el
retiro o adjuntar la resolución de la Facultad no modifica integrantes, subprocesos ni estados,
ni crea o cierra expedientes (el doble solo admite las escrituras del propio registro); se
notifica a los integrantes, al asesor y al Director de Escuela; queda auditado.
"""

import io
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
from modulos.titulacion.aplicacion.gestion import RegistrarResolucionRetiro, RegistrarRetiro
from tests.unit.titulacion.falsos_gestion import (
    ASESOR,
    DECANO,
    DIRECTOR,
    PERSONAL,
    TESISTA1,
    TESISTA2,
    Registro,
    RepoFalso,
    actor,
)

MOTIVO = "El segundo integrante comunica su retiro por motivos personales."


def registrar(repo: RepoFalso, registro: Registro) -> RegistrarRetiro:
    return RegistrarRetiro(repo, registro.ahora, registro.auditar, registro.notificar)


def resolver(repo: RepoFalso, registro: Registro) -> RegistrarResolucionRetiro:
    return RegistrarResolucionRetiro(repo, registro.ahora, registro.auditar, registro.notificar)


def segundo(repo: RepoFalso) -> Any:
    return next(i.id for i in repo.integrantes if i.usuario_id == TESISTA2)


@pytest.mark.parametrize(("usuario", "rol"), [(TESISTA1, Rol.ESTUDIANTE),
                                              (PERSONAL, Rol.PERSONAL_ADMINISTRATIVO)])
def test_registran_un_integrante_o_el_personal_sin_cambiar_el_tramite(
    usuario: Any, rol: Rol
) -> None:
    repo, registro = RepoFalso(), Registro()
    integrantes = repo.integrantes
    retiro = registrar(repo, registro).ejecutar(
        actor(usuario, rol), repo.expediente_id, segundo(repo), MOTIVO, None
    )
    assert retiro.estado == "PENDIENTE_RESOLUCION"
    # Solo se escribe el retiro: ni integrantes, ni estados, ni expedientes.
    assert repo.mutaciones == [("crear_retiro", segundo(repo))]
    assert repo.integrantes == integrantes and repo.estado == "EN_PROYECTO"
    assert [a for a, _ in registro.auditoria] == ["RETIRO_INTEGRANTE_REGISTRADO"]
    destinatarios, tipo, _ = registro.notificaciones[0]
    assert tipo == "RETIRO_INTEGRANTE"
    esperados = {TESISTA1, TESISTA2, ASESOR, DIRECTOR} - {usuario}
    assert set(destinatarios) == esperados


@pytest.mark.parametrize(("usuario", "rol"), [(DECANO, Rol.DECANO), (ASESOR, Rol.ASESOR),
                                              (DIRECTOR, Rol.DIRECTOR_ESCUELA)])
def test_otros_roles_no_registran(usuario: Any, rol: Rol) -> None:
    repo = RepoFalso()
    with pytest.raises(AccesoDenegado):
        registrar(repo, Registro()).ejecutar(
            actor(usuario, rol), repo.expediente_id, segundo(repo), MOTIVO, None
        )
    assert repo.mutaciones == []


def test_reglas_del_registro() -> None:
    a = actor(TESISTA1, Rol.ESTUDIANTE)
    individual = RepoFalso(grupal=False)
    with pytest.raises(ReglaNegocioViolada) as tesis_individual:
        registrar(individual, Registro()).ejecutar(
            a, individual.expediente_id, individual.integrantes[0].id, MOTIVO, None
        )
    assert tesis_individual.value.codigo == "TESIS_INDIVIDUAL"
    concluido = RepoFalso(estado="CONCLUIDO")
    with pytest.raises(TransicionNoPermitida):
        registrar(concluido, Registro()).ejecutar(
            a, concluido.expediente_id, segundo(concluido), MOTIVO, None
        )
    repo = RepoFalso()
    caso = registrar(repo, Registro())
    with pytest.raises(ReglaNegocioViolada):
        caso.ejecutar(a, repo.expediente_id, segundo(repo), "corto", None)
    with pytest.raises(ReglaNegocioViolada):  # integrante de otro expediente
        caso.ejecutar(a, repo.expediente_id, uuid4(), MOTIVO, None)
    with pytest.raises(ReglaNegocioViolada):  # archivo y documento a la vez
        caso.ejecutar(a, repo.expediente_id, segundo(repo), MOTIVO, repo.emitido(),
                      (io.BytesIO(b"%PDF"), "s.pdf"))
    caso.ejecutar(a, repo.expediente_id, segundo(repo), MOTIVO, None)
    with pytest.raises(Conflicto) as duplicado:
        caso.ejecutar(a, repo.expediente_id, segundo(repo), MOTIVO, None)
    assert duplicado.value.codigo == "RETIRO_YA_REGISTRADO"


def test_sustento_como_archivo() -> None:
    repo = RepoFalso()
    retiro = registrar(repo, Registro()).ejecutar(
        actor(TESISTA1, Rol.ESTUDIANTE), repo.expediente_id, segundo(repo), MOTIVO, None,
        (io.BytesIO(b"%PDF-1.4"), "sustento.pdf"),
    )
    assert [m for m, _ in repo.mutaciones] == ["guardar_sustento", "crear_retiro"]
    assert repo.documentos[retiro.sustento_id].clase == "SUSTENTO"  # type: ignore[index]


def test_resolucion_solo_la_registra_el_personal_y_no_aplica_consecuencias() -> None:
    repo, registro = RepoFalso(), Registro()
    retiro = registrar(repo, registro).ejecutar(
        actor(TESISTA1, Rol.ESTUDIANTE), repo.expediente_id, segundo(repo), MOTIVO, None
    )
    caso = resolver(repo, registro)
    for usuario, rol in ((TESISTA1, Rol.ESTUDIANTE), (DECANO, Rol.DECANO)):
        with pytest.raises(AccesoDenegado):
            caso.ejecutar(actor(usuario, rol), retiro.id, repo.emitido())
    personal = actor(PERSONAL, Rol.PERSONAL_ADMINISTRATIVO)
    with pytest.raises(ReglaNegocioViolada) as sin_numero:
        caso.ejecutar(personal, retiro.id, repo.emitido(numero=""))
    assert sin_numero.value.codigo == "DOCUMENTO_DECISION_INVALIDO"
    with pytest.raises(ReglaNegocioViolada):  # un requisito no es un documento emitido
        caso.ejecutar(personal, retiro.id, repo.emitido(clase="REQUISITO"))
    documento = repo.emitido("RF-1")
    resuelto = caso.ejecutar(personal, retiro.id, documento)
    assert resuelto.estado == "RESOLUCION_REGISTRADA" and resuelto.resolucion_id == documento
    assert [m for m, _ in repo.mutaciones] == ["crear_retiro", "registrar_resolucion_retiro"]
    assert repo.estado == "EN_PROYECTO" and len(repo.integrantes) == 2
    assert [a for a, _ in registro.auditoria][-1] == "RESOLUCION_RETIRO_REGISTRADA"
    assert {TESISTA1, TESISTA2, ASESOR, DIRECTOR} <= set(registro.notificaciones[-1][0])
    with pytest.raises(Conflicto) as ya:
        caso.ejecutar(personal, retiro.id, repo.emitido("RF-2"))
    assert ya.value.codigo == "RETIRO_YA_RESUELTO"
