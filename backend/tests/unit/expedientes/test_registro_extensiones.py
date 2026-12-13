"""Registro de extensiones del núcleo (T020; research R2, "Extensión del núcleo por
procedimiento" y "Vocabulario extensible"). Sin base de datos: los casos de uso usan un
repositorio espía que registra cualquier escritura, para comprobar que un rechazo no guarda nada.
"""

from collections.abc import Mapping
from typing import Any
from uuid import UUID, uuid4

import pytest

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    ReglaNegocioViolada,
    TransicionNoPermitida,
)
from modulos.expedientes.aplicacion.casos_uso import (
    AbrirSubproceso,
    RegistrarDecision,
    ReintentarVerificacionExterna,
)
from modulos.expedientes.aplicacion.puertos import (
    Actor,
    ContextoDecision,
    DefinicionProcedimiento,
    DocumentoDatos,
    EfectoInscrito,
    Vocabulario,
)
from modulos.expedientes.aplicacion.registro import InscripcionDuplicada, RegistroProcedimientos
from modulos.expedientes.dominio.maquina_estados import DefinicionInvalida
from modulos.identidad.dominio.permisos import Asignacion, Rol
from tests.apoyo_expedientes import (
    PROC_SIMPLE,
    PROC_SUB,
    RepositorioEspia,
    definicion_con_subprocesos,
    definicion_simple,
    dependencias_unitarias,
    expediente_datos,
    maquina_prueba,
    reglas_decision,
)


class Efecto:
    def aplicar(self, contexto: Any) -> None:  # pragma: no cover - no se ejecuta aquí
        pass


class Manejador:
    campos_adicionales = frozenset({"solicitud_prueba_id"})

    def __init__(self) -> None:
        self.aplicados: list[UUID] = []

    def validar(self, contexto: ContextoDecision, campos: Mapping[str, Any]) -> None:
        pass

    def aplicar(
        self, contexto: ContextoDecision, decision_id: UUID, campos: Mapping[str, Any]
    ) -> None:
        self.aplicados.append(decision_id)


class Verificador:
    def verificar(self, documento: DocumentoDatos) -> str:
        return "VERIFICADO"


def actor(rol: Rol) -> Actor:
    """Asignación dentro del ámbito del expediente de prueba (facultad 1, escuela 10)."""
    usuario = uuid4()
    return Actor(usuario, Asignacion(uuid4(), usuario, rol, facultad_id=1, escuela_id=10))


# --- Inscripción ----------------------------------------------------------------------------------

def test_segunda_inscripcion_del_mismo_procedimiento_falla() -> None:
    registro = RegistroProcedimientos()
    registro.inscribir_definicion(definicion_simple())
    with pytest.raises(InscripcionDuplicada):
        registro.inscribir_definicion(definicion_simple())


def test_segunda_inscripcion_del_mismo_manejador_o_verificador_falla() -> None:
    registro = RegistroProcedimientos()
    registro.inscribir_manejador(PROC_SIMPLE, "CAMBIO_PRUEBA", Manejador())
    with pytest.raises(InscripcionDuplicada):
        registro.inscribir_manejador(PROC_SIMPLE, "CAMBIO_PRUEBA", Manejador())
    registro.inscribir_manejador(PROC_SUB, "CAMBIO_PRUEBA", Manejador())  # otro procedimiento
    registro.inscribir_verificador("REQ_PRUEBA", Verificador())
    with pytest.raises(InscripcionDuplicada):
        registro.inscribir_verificador("REQ_PRUEBA", Verificador())


def test_dos_efectos_para_la_misma_transicion_fallan_al_arrancar() -> None:
    efectos = (EfectoInscrito("", "DERIVAR", Efecto()), EfectoInscrito("", "DERIVAR", Efecto()))
    with pytest.raises(DefinicionInvalida):
        definicion_simple(efectos=efectos)


def test_un_efecto_sobre_una_transicion_no_inscrita_falla() -> None:
    with pytest.raises(DefinicionInvalida):
        definicion_simple(efectos=(EfectoInscrito("", "INVENTADA", Efecto()),))


def test_una_decision_sin_regla_de_roles_y_estados_falla() -> None:
    with pytest.raises(DefinicionInvalida):
        DefinicionProcedimiento(PROC_SIMPLE, maquina=maquina_prueba(),
                                decisiones=reglas_decision()[1:])


def test_mismo_valor_inscrito_por_dos_procedimientos_no_es_duplicado() -> None:
    registro = RegistroProcedimientos()
    registro.inscribir_definicion(definicion_simple())
    registro.inscribir_definicion(definicion_con_subprocesos())
    for procedimiento in (PROC_SIMPLE, PROC_SUB):
        registro.validar_vocabulario(procedimiento, Vocabulario.DECISION, "DICTAMEN_PRUEBA")


# --- Vocabulario y definiciones no inscritas ------------------------------------------------------

@pytest.mark.parametrize(
    ("categoria", "valor"),
    [
        (Vocabulario.DECISION, "OTRA_DECISION"),
        (Vocabulario.TRAMITE, "OTRO_TRAMITE"),
        (Vocabulario.ALERTA, "OTRA_ALERTA"),
        (Vocabulario.NOTIFICACION, "OTRA_NOTIFICACION"),
    ],
)
def test_valor_no_inscrito_responde_tipo_no_registrado(categoria: Vocabulario, valor: str) -> None:
    registro = RegistroProcedimientos()
    registro.inscribir_definicion(definicion_simple())
    with pytest.raises(ReglaNegocioViolada) as error:
        registro.validar_vocabulario(PROC_SIMPLE, categoria, valor)
    assert error.value.codigo == "TIPO_NO_REGISTRADO"


def test_valores_inscritos_y_genericos_se_aceptan() -> None:
    registro = RegistroProcedimientos()
    registro.inscribir_definicion(definicion_simple())
    registro.validar_vocabulario(PROC_SIMPLE, Vocabulario.TRAMITE, "TRAMITE_PRUEBA")
    registro.validar_vocabulario(PROC_SIMPLE, Vocabulario.ALERTA, "ALERTA_PRUEBA")
    registro.validar_vocabulario(PROC_SIMPLE, Vocabulario.NOTIFICACION, "NOTIFICACION_PRUEBA")
    # Genéricos del núcleo, sin inscripción y aunque el procedimiento no esté inscrito:
    for categoria, valor in [(Vocabulario.ALERTA, "POR_VENCER"), (Vocabulario.ALERTA, "VENCIDO"),
                             (Vocabulario.NOTIFICACION, "ETAPA_ASIGNADA"),
                             (Vocabulario.NOTIFICACION, "DECISION")]:
        RegistroProcedimientos().validar_vocabulario(PROC_SUB, categoria, valor)


def test_procedimiento_o_subproceso_no_inscrito() -> None:
    registro = RegistroProcedimientos()
    with pytest.raises(Conflicto) as error:
        registro.definicion(PROC_SIMPLE)
    assert error.value.codigo == "PROCEDIMIENTO_NO_REGISTRADO"
    registro.inscribir_definicion(definicion_con_subprocesos())
    with pytest.raises(Conflicto) as error:
        registro.maquina(PROC_SUB, "FASE_INVENTADA")
    assert error.value.codigo == "PROCEDIMIENTO_NO_REGISTRADO"


def test_abrir_un_tipo_de_subproceso_no_inscrito() -> None:
    registro = RegistroProcedimientos()
    registro.inscribir_definicion(definicion_con_subprocesos())
    expediente = expediente_datos(PROC_SUB, "EN_FASE_A")
    repo = RepositorioEspia(expediente)
    dependencias, _, _ = dependencias_unitarias(repo, registro)
    with pytest.raises(Conflicto) as error:
        AbrirSubproceso(dependencias).ejecutar(
            actor(Rol.DIRECTOR_ESCUELA), expediente.id, "FASE_INVENTADA"
        )
    assert error.value.codigo == "PROCEDIMIENTO_NO_REGISTRADO"
    assert repo.escrituras == []


# --- Decisiones -----------------------------------------------------------------------------------

def _decision(
    registro: RegistroProcedimientos, rol: Rol, tipo: str, *, estado: str = "EN_COMISION",
    campos: dict[str, Any] | None = None,
) -> tuple[RepositorioEspia, list[Any]]:
    expediente = expediente_datos(estado=estado)
    repo = RepositorioEspia(expediente)
    dependencias, auditor, _ = dependencias_unitarias(repo, registro)
    RegistrarDecision(dependencias).ejecutar(
        actor(rol), expediente.id, tipo, "FAVORABLE", uuid4(), campos=campos
    )
    return repo, auditor.eventos  # pragma: no cover - las pruebas esperan un error


@pytest.fixture
def registro() -> RegistroProcedimientos:
    registro = RegistroProcedimientos()
    registro.inscribir_definicion(definicion_simple())
    return registro


def test_tipo_con_manejador_sin_inscribir_no_guarda_nada(registro: RegistroProcedimientos) -> None:
    expediente = expediente_datos(estado="EN_REVISION")
    repo = RepositorioEspia(expediente)
    dependencias, _, _ = dependencias_unitarias(repo, registro)
    with pytest.raises(Conflicto) as error:
        RegistrarDecision(dependencias).ejecutar(
            actor(Rol.DIRECTOR_ESCUELA), expediente.id, "CAMBIO_PRUEBA", "FAVORABLE",
            uuid4(),
        )
    assert error.value.codigo == "MANEJADOR_NO_REGISTRADO"
    assert repo.escrituras == []


def test_campo_adicional_con_tipo_sin_manejador(registro: RegistroProcedimientos) -> None:
    with pytest.raises(ReglaNegocioViolada) as error:
        _decision(registro, Rol.COMISION_DICTAMINADORA, "DICTAMEN_PRUEBA",
                  campos={"solicitud_prueba_id": str(uuid4())})
    assert error.value.codigo == "CAMPO_NO_ADMITIDO"


def test_campo_adicional_no_declarado_por_el_manejador(registro: RegistroProcedimientos) -> None:
    registro.inscribir_manejador(PROC_SIMPLE, "CAMBIO_PRUEBA", Manejador())
    with pytest.raises(ReglaNegocioViolada) as error:
        _decision(registro, Rol.DIRECTOR_ESCUELA, "CAMBIO_PRUEBA",
                  campos={"otro_campo": "x"})
    assert error.value.codigo == "CAMPO_NO_ADMITIDO"


def test_tipo_de_decision_no_inscrito(registro: RegistroProcedimientos) -> None:
    with pytest.raises(ReglaNegocioViolada) as error:
        _decision(registro, Rol.COMISION_DICTAMINADORA, "DECISION_INVENTADA")
    assert error.value.codigo == "TIPO_NO_REGISTRADO"


def test_rol_no_admitido_por_el_procedimiento_para_ese_tipo(
    registro: RegistroProcedimientos,
) -> None:
    """PERSONAL_ADMINISTRATIVO tiene REGISTRAR_DECISION, pero el procedimiento de prueba solo
    le admite ACTO_PRUEBA."""
    with pytest.raises(AccesoDenegado):
        _decision(registro, Rol.PERSONAL_ADMINISTRATIVO, "DICTAMEN_PRUEBA")


def test_estado_no_admitido_para_ese_tipo(registro: RegistroProcedimientos) -> None:
    with pytest.raises(TransicionNoPermitida):
        _decision(registro, Rol.COMISION_DICTAMINADORA, "DICTAMEN_PRUEBA", estado="EN_REVISION")


def test_rechazos_de_decision_no_escriben(registro: RegistroProcedimientos) -> None:
    for rol, tipo, estado in [
        (Rol.PERSONAL_ADMINISTRATIVO, "DICTAMEN_PRUEBA", "EN_COMISION"),
        (Rol.COMISION_DICTAMINADORA, "DICTAMEN_PRUEBA", "EN_REVISION"),
    ]:
        expediente = expediente_datos(estado=estado)
        repo = RepositorioEspia(expediente)
        dependencias, auditor, canal = dependencias_unitarias(repo, registro)
        with pytest.raises((AccesoDenegado, TransicionNoPermitida)):
            RegistrarDecision(dependencias).ejecutar(
                actor(rol), expediente.id, tipo, "FAVORABLE", uuid4()
            )
        assert repo.escrituras == [] and canal.enviadas == []
        # Solo el acceso denegado queda en la auditoría, con el rol activo.
        assert [e.accion for e in auditor.eventos] == (
            ["ACCESO_DENEGADO"] if rol is Rol.PERSONAL_ADMINISTRATIVO else []
        )
        assert all(e.rol_activo == rol.value for e in auditor.eventos)


# --- Verificación externa -------------------------------------------------------------------------

def test_reintento_sin_verificador_no_cambia_el_documento(
    registro: RegistroProcedimientos,
) -> None:
    expediente = expediente_datos(estado="BORRADOR")
    documento = DocumentoDatos(
        uuid4(), expediente.id, None, "REQUISITO", 1, "REQ_SIN_VERIFICADOR", "ruta", "a.pdf",
        "application/pdf", "0" * 64, "", None, None, "NO_DISPONIBLE",
        expediente.integrantes[0].usuario_id, expediente.creado_en, None,
    )
    repo = RepositorioEspia(expediente, documento=documento)
    dependencias, _, _ = dependencias_unitarias(repo, registro)
    estudiante = Actor(
        expediente.integrantes[0].usuario_id,
        Asignacion(uuid4(), expediente.integrantes[0].usuario_id, Rol.ESTUDIANTE),
    )
    with pytest.raises(Conflicto) as error:
        ReintentarVerificacionExterna(dependencias).ejecutar(estudiante, documento.id)
    assert error.value.codigo == "VERIFICADOR_NO_REGISTRADO"
    assert repo.escrituras == []
