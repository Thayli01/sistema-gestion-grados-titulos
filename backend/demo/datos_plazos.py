"""Datos de demostración de plazos (T124; US4; quickstart V12–V14). Datos ficticios.

Dos expedientes de bachiller nuevos, de estudiantes de demostración nuevos, detenidos en la
etapa de la Comisión dictaminadora (BAC_COMISION, 05 días hábiles, Art. 11):
- 90000015 (DEMO-0015): derivado 10 días hábiles antes de la carga → plazo vencido;
- 90000016 (DEMO-0016): derivado 4 días hábiles antes → vence el siguiente día hábil (por vencer).
Las etapas se crean con la fecha fijada de desarrollo puesta temporalmente en esos días y se
restituye la que hubiera. Los expedientes existentes no se tocan; el estado no cambia por el
vencimiento (FR-025). Las alertas las registra `revisar_plazos` (servicio `programador`).

Feriado para V14: los días no laborables de la demo (`fabricas.DIAS_NO_LABORABLES`) ya incluyen
el 15/03/2027, que cae dentro de un plazo de 15 días hábiles contado desde el 05/03/2027.

Idempotente: no crea nada para un estudiante que ya tiene un expediente de bachiller.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from demo.datos_bachiller import (
    DNI_RESPONSABLES,
    _actor,
    _adjuntar_requisitos,
    _archivo,
    _estudiante,
)
from modulos.bachiller.dominio.procedimiento import PROCEDIMIENTO
from modulos.catalogos.infraestructura.modelos import EscuelaProfesional
from modulos.compartido.infraestructura.fecha_fijada import (
    guardar_fecha_fijada,
    leer_fecha_fijada,
    obtener_reloj,
)
from modulos.expedientes.aplicacion.casos_uso import (
    CrearExpediente,
    EjecutarTransicion,
    EnviarExpediente,
)
from modulos.expedientes.aplicacion.recepcion import RegistrarRecepcionFisica
from modulos.expedientes.infraestructura.composicion import caso
from modulos.expedientes.infraestructura.modelos import Expediente
from modulos.expedientes.infraestructura.repositorios import CalendarioCatalogos
from modulos.identidad.infraestructura.modelos import Rol, Usuario

LIMA = ZoneInfo("America/Lima")
# (dni, nombre, código, días hábiles antes de hoy en que se derivó a la Comisión)
ESTUDIANTES_PLAZOS = (
    ("90000015", "Elena", "DEMO-0015", 10),
    ("90000016", "Fabio", "DEMO-0016", 4),
)


def _dia_habil_anterior(hoy: date, cuantos: int) -> date:
    calendario = CalendarioCatalogos().calendario()
    dia, faltan = hoy, cuantos
    while faltan:
        dia -= timedelta(days=1)
        if calendario.es_habil(dia):
            faltan -= 1
    return dia


def crear_expedientes_plazos(clave: str) -> int:
    escuela = EscuelaProfesional.objects.get(codigo="DEMO-SIS")
    responsables = {rol: Usuario.objects.get(dni=dni) for rol, dni in DNI_RESPONSABLES.items()}
    hoy = obtener_reloj().ahora().astimezone(LIMA).date()
    previa = leer_fecha_fijada()
    creados = 0
    try:
        for dni, nombre, codigo, dias in ESTUDIANTES_PLAZOS:
            usuario = _estudiante(dni, nombre, codigo, escuela, clave)
            if Expediente.objects.filter(
                procedimiento=PROCEDIMIENTO, integrantes__estudiante_id=usuario.pk
            ).exists():
                continue
            momento = datetime.combine(_dia_habil_anterior(hoy, dias), time(10), LIMA)
            guardar_fecha_fijada(momento)
            alumno = _actor(usuario, Rol.ESTUDIANTE)
            expediente = caso(CrearExpediente).ejecutar(
                alumno, PROCEDIMIENTO, escuela.pk, [usuario.pk]
            )
            _adjuntar_requisitos(alumno, expediente.id, list(
                expediente.parametros_congelados["requisitos"]
            ))
            caso(EnviarExpediente).ejecutar(alumno, expediente.id)
            caso(RegistrarRecepcionFisica).ejecutar(
                _actor(responsables[Rol.MESA_PARTES], Rol.MESA_PARTES),
                expediente.id,
                f"EXP-DEMO-{dni[-2:]}",
                momento,
                _archivo("constancia.pdf"),
            )
            caso(EjecutarTransicion).ejecutar(
                _actor(responsables[Rol.DIRECTOR_ESCUELA], Rol.DIRECTOR_ESCUELA),
                expediente.id,
                "DERIVAR_COMISION",
            )
            creados += 1
    finally:
        guardar_fecha_fijada(previa)
    return creados
