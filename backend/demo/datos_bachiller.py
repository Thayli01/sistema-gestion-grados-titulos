"""Datos de demostración de bachiller (T071; Principio X). Todo es ficticio.

- Requisitos a)–i) del Art. 10 (RCU N.° 3403-2024-UNSCH-CU) desde `bachiller.dominio.requisitos`.
  El literal i) (certificación del INDI) se configura **por programa** (Art. 9): en la demostración
  la Escuela de Civil no cursó las asignaturas de idioma y la exige; la de Sistemas sí las cursó.
  Los requisitos provisionales de una versión anterior ("texto pendiente de transcripción") se
  marcan como no vigentes; no se borran.
- Plazos (Art. 11–12): BAC_ESCUELA = 05, BAC_COMISION = 05 y BAC_FACULTAD = 07 días hábiles.
- Expedientes de bachiller en distintas etapas, creados con los casos de uso del núcleo (código,
  parámetros congelados, etapas y auditoría reales) y con archivos generados en memoria.
"""

import io
from collections.abc import Iterable
from datetime import datetime
from typing import Any
from uuid import UUID

from demo.fabricas import apellidos
from modulos.bachiller.dominio.procedimiento import PROCEDIMIENTO
from modulos.bachiller.dominio.requisitos import (
    DATO,
    VERIFICACION_EXTERNA,
    requisitos_de_programa,
)
from modulos.catalogos.infraestructura.modelos import (
    EscuelaProfesional,
    ParametroPlazo,
    TipoRequisito,
    UnidadPlazo,
)
from modulos.expedientes.aplicacion.casos_uso import (
    AdjuntarDocumento,
    ArchivoNuevo,
    CrearExpediente,
    EjecutarTransicion,
    EnviarExpediente,
    RegistrarDecision,
    RegistrarObservacion,
)
from modulos.expedientes.aplicacion.puertos import Actor
from modulos.expedientes.aplicacion.recepcion import RegistrarRecepcionFisica
from modulos.expedientes.infraestructura.composicion import caso
from modulos.expedientes.infraestructura.modelos import Expediente
from modulos.identidad.infraestructura.modelos import (
    AsignacionRol,
    Estudiante,
    Rol,
    Usuario,
)
from modulos.identidad.infraestructura.sesion import RepositorioAsignacionesOrm

PROVISIONALES = (
    "BAC_REQ_A",
    "BAC_REQ_C",
    "BAC_REQ_D",
    "BAC_REQ_E",
    "BAC_REQ_F",
    "BAC_REQ_G",
    "BAC_REQ_H",
    "BAC_IDIOMA",
)

PLAZOS = (
    (
        "BAC_ESCUELA",
        "Trámite del expediente de la Escuela a la Comisión (evento de inicio pendiente)",
        "Art. 11",
        5,
    ),
    ("BAC_COMISION", "Dictamen de la Comisión desde que recibe el expediente", "Art. 11", 5),
    (
        "BAC_FACULTAD",
        "Elevación de la Facultad a la Unidad desde la recepción del dictamen",
        "Art. 12",
        7,
    ),
)

Programa = tuple[EscuelaProfesional, bool, str]  # (escuela, idioma en el plan, idiomas)


def crear_requisitos(programas: Iterable[Programa]) -> int:
    """Crea o actualiza los requisitos del Art. 10; devuelve cuántos creó."""
    creados = 0
    TipoRequisito.objects.filter(procedimiento=PROCEDIMIENTO, codigo__in=PROVISIONALES).update(
        vigente=False
    )
    programas = list(programas)
    generales = requisitos_de_programa(True)
    for requisito in generales:
        _, nuevo = TipoRequisito.objects.update_or_create(
            procedimiento=PROCEDIMIENTO,
            codigo=requisito.codigo,
            escuela=None,
            defaults={
                "descripcion": requisito.descripcion,
                "articulo": requisito.articulo,
                "tipo_dato": requisito.tipo_dato,
                "obligatorio": True,
                "vigente": True,
            },
        )
        creados += int(nuevo)
    for escuela, idioma_en_plan, idiomas in programas:
        for requisito in requisitos_de_programa(idioma_en_plan, idiomas)[len(generales) :]:
            _, nuevo = TipoRequisito.objects.update_or_create(
                procedimiento=PROCEDIMIENTO,
                codigo=requisito.codigo,
                escuela=escuela,
                defaults={
                    "descripcion": requisito.descripcion,
                    "articulo": requisito.articulo,
                    "tipo_dato": requisito.tipo_dato,
                    "obligatorio": True,
                    "vigente": True,
                },
            )
            creados += int(nuevo)
    return creados


def crear_plazos() -> int:
    creados = 0
    for codigo, descripcion, articulo, dias in PLAZOS:
        _, nuevo = ParametroPlazo.objects.update_or_create(
            codigo=codigo,
            escuela=None,
            defaults={
                "descripcion": descripcion,
                "articulo": articulo,
                "cantidad": dias,
                "unidad": UnidadPlazo.DIAS_HABILES,
            },
        )
        creados += int(nuevo)
    return creados


# --- Expedientes en distintas etapas ---------------------------------------------------------

# (DNI, nombre, código de estudiante, escuela, etapa a la que se lleva)
ESTUDIANTES_EXPEDIENTES = (
    ("90000010", "Beatriz", "DEMO-0010", "DEMO-CIV", "BORRADOR"),
    ("90000011", "Bruno", "DEMO-0011", "DEMO-SIS", "PENDIENTE_RECEPCION_FISICA"),
    ("90000012", "Camila", "DEMO-0012", "DEMO-SIS", "EN_COMISION"),
    ("90000013", "César", "DEMO-0013", "DEMO-SIS", "OBSERVADO"),
    ("90000014", "Daniela", "DEMO-0014", "DEMO-SIS", "EN_FACULTAD"),
)
DNI_RESPONSABLES = {
    Rol.MESA_PARTES: "90000008",
    Rol.DIRECTOR_ESCUELA: "90000003",
    Rol.COMISION_DICTAMINADORA: "90000004",
}
PDF = b"%PDF-1.4\n% documento ficticio de demostracion\n"
FECHA_OFICIAL = datetime.fromisoformat("2026-12-11T10:00:00-05:00")


def _archivo(nombre: str) -> ArchivoNuevo:
    return ArchivoNuevo(io.BytesIO(PDF), nombre)


def _actor(usuario: Usuario, rol: Rol) -> Actor:
    asignacion = next(
        a for a in RepositorioAsignacionesOrm().vigentes_de(usuario.pk) if a.rol.value == rol.value
    )
    return Actor(usuario.pk, asignacion)


def _estudiante(
    dni: str, nombre: str, codigo: str, escuela: EscuelaProfesional, clave: str
) -> Usuario:
    usuario = Usuario.objects.filter(dni=dni).first()
    if usuario is None:
        usuario = Usuario.objects.create_user(
            dni=dni,
            password=clave,
            correo=f"estudiante.{dni[-2:]}@demo.test",
            nombres=nombre,
            **apellidos(dni),
        )
    AsignacionRol.objects.get_or_create(
        usuario=usuario, rol=Rol.ESTUDIANTE, escuela=escuela, vigente=True
    )
    Estudiante.objects.get_or_create(
        usuario=usuario, defaults={"codigo": codigo, "escuela": escuela}
    )
    return usuario


def _adjuntar_requisitos(
    actor: Actor, expediente_id: UUID, requisitos: list[dict[str, Any]], cuantos: int | None = None
) -> None:
    for requisito in requisitos[:cuantos]:
        datos: dict[str, Any] | None = None
        archivo: ArchivoNuevo | None = _archivo(f"{requisito['codigo'].lower()}.pdf")
        if requisito["tipo_dato"] == DATO:
            datos, archivo = (
                {"valor": "2024" if "ANIO" in requisito["codigo"] else "2019-03-18"},
                None,
            )
        elif requisito["tipo_dato"] == VERIFICACION_EXTERNA:
            datos = {"numero_recibo": f"REC-{actor.usuario_id.hex[:6].upper()}"}
        caso(AdjuntarDocumento).ejecutar(
            actor,
            expediente_id,
            "REQUISITO",
            archivo=archivo,
            tipo_requisito=requisito["codigo"],
            datos=datos,
        )


def crear_expedientes(clave: str) -> int:
    """Lleva un expediente por estudiante de demostración hasta su etapa. Idempotente: no crea
    nada para un estudiante que ya tiene un expediente de bachiller."""
    escuelas = {
        e.codigo: e for e in EscuelaProfesional.objects.filter(codigo__in={"DEMO-CIV", "DEMO-SIS"})
    }
    responsables = {rol: Usuario.objects.get(dni=dni) for rol, dni in DNI_RESPONSABLES.items()}
    creados = 0
    for dni, nombre, codigo, escuela_codigo, meta in ESTUDIANTES_EXPEDIENTES:
        usuario = _estudiante(dni, nombre, codigo, escuelas[escuela_codigo], clave)
        if Expediente.objects.filter(
            procedimiento=PROCEDIMIENTO, integrantes__estudiante_id=usuario.pk
        ).exists():
            continue
        _llevar_hasta(usuario, escuelas[escuela_codigo], dni, meta, responsables)
        creados += 1
    return creados


def _llevar_hasta(
    usuario: Usuario,
    escuela: EscuelaProfesional,
    dni: str,
    meta: str,
    responsables: dict[Rol, Usuario],
) -> None:
    alumno = _actor(usuario, Rol.ESTUDIANTE)
    expediente = caso(CrearExpediente).ejecutar(alumno, PROCEDIMIENTO, escuela.pk, [usuario.pk])
    requisitos = list(expediente.parametros_congelados["requisitos"])
    if meta == "BORRADOR":
        _adjuntar_requisitos(alumno, expediente.id, requisitos, 3)  # incompleto
        return
    _adjuntar_requisitos(alumno, expediente.id, requisitos)
    caso(EnviarExpediente).ejecutar(alumno, expediente.id)
    if meta == "PENDIENTE_RECEPCION_FISICA":
        return
    caso(RegistrarRecepcionFisica).ejecutar(
        _actor(responsables[Rol.MESA_PARTES], Rol.MESA_PARTES),
        expediente.id,
        f"EXP-DEMO-{dni[-2:]}",
        FECHA_OFICIAL,
        _archivo("constancia.pdf"),
    )
    caso(EjecutarTransicion).ejecutar(
        _actor(responsables[Rol.DIRECTOR_ESCUELA], Rol.DIRECTOR_ESCUELA),
        expediente.id,
        "DERIVAR_COMISION",
    )
    if meta == "OBSERVADO":
        caso(RegistrarObservacion).ejecutar(
            _actor(responsables[Rol.COMISION_DICTAMINADORA], Rol.COMISION_DICTAMINADORA),
            expediente.id,
            ["Adjunte una copia legible del certificado de estudios."],
        )
    elif meta == "EN_FACULTAD":
        _dictamen_y_elevacion(expediente.id, responsables)


def _dictamen_y_elevacion(expediente_id: UUID, responsables: dict[Rol, Usuario]) -> None:
    comision = _actor(responsables[Rol.COMISION_DICTAMINADORA], Rol.COMISION_DICTAMINADORA)
    documento = caso(AdjuntarDocumento).ejecutar(
        comision,
        expediente_id,
        "DICTAMEN",
        archivo=_archivo("dictamen.pdf"),
        numero="DICT-DEMO-001-2026",
        fecha_emision=FECHA_OFICIAL.date(),
    )
    caso(RegistrarDecision).ejecutar(
        comision, expediente_id, "DICTAMEN_COMISION", "FAVORABLE", documento.id
    )
    caso(EjecutarTransicion).ejecutar(
        _actor(responsables[Rol.DIRECTOR_ESCUELA], Rol.DIRECTOR_ESCUELA),
        expediente_id,
        "ELEVAR_DECANATO",
    )
