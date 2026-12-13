"""Datos ficticios y procedimiento de prueba para las pruebas de integración del núcleo de
expedientes (T046, T168, T169, T181). El procedimiento de prueba se inscribe en
`REGISTRO.aislado()`, que restaura el registro al terminar."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import pytest

from modulos.catalogos.infraestructura.modelos import (
    EscuelaProfesional,
    Facultad,
    ParametroPlazo,
    TipoRequisito,
)
from modulos.compartido.aplicacion.puertos import NotificacionSaliente
from modulos.expedientes.aplicacion.casos_uso import CrearExpediente
from modulos.expedientes.aplicacion.puertos import ExpedienteDatos
from modulos.expedientes.aplicacion.registro import REGISTRO, RegistroProcedimientos
from modulos.expedientes.infraestructura import composicion
from modulos.identidad.infraestructura.modelos import AsignacionRol, Estudiante, Rol, Usuario
from tests.apoyo_expedientes import (
    PROC_SIMPLE,
    PROC_SUB,
    definicion_con_subprocesos,
    definicion_simple,
)

from .utiles import CLAVE, actor, caso


@pytest.fixture(autouse=True)
def documentos_en_directorio_temporal(settings: Any, tmp_path: Any) -> None:
    settings.STORAGE_BACKEND = "local"
    settings.DOCUMENTOS_DIR = str(tmp_path / "documentos")


class CanalEnMemoria:
    def __init__(self) -> None:
        self.enviadas: list[NotificacionSaliente] = []

    def enviar(self, notificacion: NotificacionSaliente) -> None:
        self.enviadas.append(notificacion)


@pytest.fixture
def canal(monkeypatch: pytest.MonkeyPatch) -> CanalEnMemoria:
    """Sustituye el adaptador de consola por uno en memoria para inspeccionar el puerto."""
    canal = CanalEnMemoria()
    monkeypatch.setattr(composicion, "CanalConsola", lambda: canal)
    return canal


@pytest.fixture
def registro_prueba() -> Iterator[RegistroProcedimientos]:
    with REGISTRO.aislado() as registro:
        registro.inscribir_definicion(definicion_simple())
        registro.inscribir_definicion(definicion_con_subprocesos())
        yield registro


@pytest.fixture
def facultad(db: Any) -> Facultad:
    return Facultad.objects.create(codigo="FPR", nombre="Facultad Ficticia de Pruebas")


@pytest.fixture
def escuela(facultad: Facultad) -> EscuelaProfesional:
    return EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EPP", nombre="Escuela Ficticia de Pruebas",
        permite_tesis_grupal=True,
    )


@pytest.fixture
def otra_escuela(db: Any) -> EscuelaProfesional:
    otra = Facultad.objects.create(codigo="FOT", nombre="Otra Facultad Ficticia")
    return EscuelaProfesional.objects.create(facultad=otra, codigo="EOT", nombre="Otra Escuela")


@pytest.fixture
def catalogo(escuela: EscuelaProfesional) -> dict[str, TipoRequisito]:
    requisitos = {
        "REQ_SOLICITUD": TipoRequisito.objects.create(
            procedimiento=PROC_SIMPLE, codigo="REQ_SOLICITUD", descripcion="Solicitud ficticia",
            articulo="Art. 0", tipo_dato="ARCHIVO_PDF",
        ),
        "REQ_RECIBO": TipoRequisito.objects.create(
            procedimiento=PROC_SIMPLE, codigo="REQ_RECIBO", descripcion="Recibo ficticio",
            articulo="Art. 0", tipo_dato="VERIFICACION_EXTERNA",
        ),
        "REQ_OPCIONAL": TipoRequisito.objects.create(
            procedimiento=PROC_SIMPLE, codigo="REQ_OPCIONAL", descripcion="Opcional ficticio",
            articulo="Art. 0", tipo_dato="DATO", obligatorio=False,
        ),
        "REQ_FASE_A": TipoRequisito.objects.create(
            procedimiento=PROC_SUB, subproceso="FASE_A", codigo="REQ_FASE_A",
            descripcion="Documento ficticio de la fase A", articulo="Art. 0",
            tipo_dato="ARCHIVO_PDF",
        ),
    }
    for codigo, cantidad in (("P_REVISION", 5), ("P_COMISION", 7), ("P_LEVANTAMIENTO", 7)):
        ParametroPlazo.objects.create(
            codigo=codigo, descripcion=f"Plazo ficticio {codigo}", articulo="Art. 0",
            cantidad=cantidad, unidad="DIAS_HABILES",
        )
    return requisitos


@dataclass
class Personas:
    estudiante: Usuario
    estudiante_2: Usuario
    ajeno: Usuario
    mesa: Usuario
    personal: Usuario
    director: Usuario
    comision: Usuario
    decano: Usuario
    asesor: Usuario
    administrador: Usuario


@pytest.fixture
def crear_usuario(db: Any) -> Callable[..., Usuario]:
    contador = iter(range(30_000_000, 99_999_999))

    def crear(*asignaciones: dict[str, Any], estudiante_de: EscuelaProfesional | None = None,
              nombres: str = "Persona") -> Usuario:
        n = next(contador)
        usuario = Usuario.objects.create_user(
            dni=f"{n:08d}", correo=f"persona{n}@ejemplo.test", password=CLAVE,
            nombres=nombres, apellido_paterno="Ficticia", apellido_materno="Prueba",
        )
        if estudiante_de is not None:
            Estudiante.objects.create(usuario=usuario, codigo=f"E{n}", escuela=estudiante_de)
        for datos in asignaciones:
            AsignacionRol.objects.create(usuario=usuario, **datos)
        return usuario

    return crear


@pytest.fixture
def personas(
    crear_usuario: Callable[..., Usuario], facultad: Facultad, escuela: EscuelaProfesional,
    otra_escuela: EscuelaProfesional,
) -> Personas:
    def estudiante(de: EscuelaProfesional, nombres: str) -> Usuario:
        return crear_usuario({"rol": Rol.ESTUDIANTE, "escuela": de}, estudiante_de=de,
                             nombres=nombres)

    return Personas(
        estudiante=estudiante(escuela, "Tesista Uno"),
        estudiante_2=estudiante(escuela, "Tesista Dos"),
        ajeno=estudiante(otra_escuela, "Tesista Ajeno"),
        mesa=crear_usuario({"rol": Rol.MESA_PARTES, "facultad": facultad}),
        personal=crear_usuario({"rol": Rol.PERSONAL_ADMINISTRATIVO, "facultad": facultad}),
        director=crear_usuario({"rol": Rol.DIRECTOR_ESCUELA, "escuela": escuela},
                               nombres="Directora Ficticia"),
        comision=crear_usuario({"rol": Rol.COMISION_DICTAMINADORA, "facultad": facultad}),
        decano=crear_usuario({"rol": Rol.DECANO, "facultad": facultad}),
        asesor=crear_usuario({"rol": Rol.ASESOR}),
        administrador=crear_usuario({"rol": Rol.ADMINISTRADOR}),
    )


@pytest.fixture
def crear_expediente(
    registro_prueba: RegistroProcedimientos, catalogo: dict[str, TipoRequisito],
    escuela: EscuelaProfesional, personas: Personas,
) -> Callable[..., ExpedienteDatos]:
    def crear(procedimiento: str = PROC_SIMPLE, *estudiantes: Usuario) -> ExpedienteDatos:
        integrantes = estudiantes or (personas.estudiante,)
        return caso(CrearExpediente).ejecutar(
            actor(integrantes[0]), procedimiento, escuela.pk, [e.pk for e in integrantes]
        )

    return crear
