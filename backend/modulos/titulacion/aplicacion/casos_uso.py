"""Casos de uso propios de la titulación por tesis (T105–T106; US3, US5, US6).

Las acciones genéricas (envío, recepción física, transiciones, observaciones, decisiones y
documentos) son las del núcleo de expedientes. Aquí solo está lo que el núcleo no conoce:
- `IniciarTitulacion`: crea el expediente con uno o dos integrantes, verifica el grado de
  bachiller de cada uno y el perfil del asesor con los servicios simulados (FR-011, FR-012).
- `SugerirPresidente`: propone como presidente al de mayor categoría y antigüedad (Art. 16).
- Sustentación: programar, publicar, suspender y reprogramar, calificar y cerrar la calificación
  con la nota final y el resultado (FR-017–FR-019; Art. 35–45).
- `IniciarTramiteTitulo`: precarga los requisitos ya conocidos del trámite de título del
  integrante autenticado (US6, escenario 1). No crea el subproceso ni confiere el título.

La nominación del jurado y la aprobación de la sustentación son decisiones 🔒 del núcleo con
manejador propio (infraestructura/registro.py).
"""

from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Protocol
from uuid import UUID

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    NoEncontrado,
    ReglaNegocioViolada,
    TransicionNoPermitida,
)
from modulos.expedientes.aplicacion.puertos import Actor, ExpedienteDatos, SubprocesoDatos
from modulos.identidad.dominio.permisos import Accion, AmbitoExpediente, Rol, puede
from modulos.integraciones.aplicacion.puertos import PersonalDocente, RegistroAcademico

from ..dominio.procedimiento import PROCEDIMIENTO
from ..proyecto.dominio.reglas import (
    DocenteVerificado,
    presidente_sugerido,
    puede_ser_asesor,
    validar_integrantes,
)
from ..sustentacion.dominio import calificacion as cal
from ..sustentacion.dominio.maquina import PROGRAMAR, REPROGRAMAR, RESULTADO

# --- Datos ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FichaTesista:
    usuario_id: UUID
    codigo: str
    dni: str
    escuela_id: int
    permite_tesis_grupal: bool


@dataclass(frozen=True)
class CuentaDocente:
    usuario_id: UUID
    dni: str
    nombre: str


@dataclass(frozen=True)
class MiembroDatos:
    id: UUID
    docente_id: UUID
    nombre: str
    cargo: str
    es_asesor: bool
    verificacion: Mapping[str, Any]


@dataclass(frozen=True)
class SustentacionDatos:
    id: UUID
    expediente_id: UUID
    intento: int
    fecha_hora: datetime
    lugar: str
    preside_id: UUID
    publicada_en: datetime | None
    estado: str
    nota_final: int | None
    resultado: str
    con_observaciones: bool
    cerrada_en: datetime | None


@dataclass(frozen=True)
class SustentacionResultado:
    sustentacion: SustentacionDatos
    advertencias: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class NuevoProyecto:
    titulo: str
    linea_investigacion: str
    enfoque: str
    asesor_id: UUID
    segundo_integrante_codigo: str = ""
    coasesor: Mapping[str, Any] | None = None


# --- Puertos ----------------------------------------------------------------------------------


class RepositorioTitulacion(Protocol):
    def transaccion(self) -> AbstractContextManager[None]: ...

    def ficha(self, usuario_id: UUID) -> FichaTesista | None: ...

    def ficha_por_codigo(self, codigo: str) -> FichaTesista | None: ...

    def bloquear_cuenta(self, usuario_id: UUID) -> None: ...

    def titulacion_en_curso(self, usuario_id: UUID) -> bool: ...

    def docente(self, usuario_id: UUID) -> CuentaDocente | None: ...

    def guardar_proyecto(self, expediente_id: UUID, datos: Mapping[str, Any]) -> None: ...

    def ambito(self, expediente_id: UUID) -> AmbitoExpediente | None: ...

    def subprocesos(self, expediente_id: UUID) -> list[SubprocesoDatos]: ...

    def miembros_vigentes(self, expediente_id: UUID) -> list[MiembroDatos]: ...

    def sustentaciones(self, expediente_id: UUID) -> list[SustentacionDatos]: ...

    def sustentacion(
        self, sustentacion_id: UUID, *, bloquear: bool = False
    ) -> SustentacionDatos | None: ...

    def crear_sustentacion(
        self,
        expediente_id: UUID,
        intento: int,
        fecha_hora: datetime,
        lugar: str,
        preside_id: UUID,
        ahora: datetime,
    ) -> UUID: ...

    def actualizar_sustentacion(self, sustentacion_id: UUID, **campos: Any) -> None: ...

    def guardar_calificacion(
        self, sustentacion_id: UUID, miembro_id: UUID, nota: int, en: datetime
    ) -> None: ...

    def calificaciones(self, sustentacion_id: UUID) -> dict[UUID, int]: ...

    def url_repositorio(self, expediente_id: UUID) -> str: ...

    def requisitos_presentados(self, subproceso_id: UUID) -> frozenset[str]: ...


Auditar = Callable[[Actor, str, UUID, Mapping[str, Any]], None]
CrearExpediente = Callable[[Actor, str, int, Sequence[UUID]], ExpedienteDatos]
AbrirSubproceso = Callable[[Actor, UUID, str], UUID]
AplicarTransicion = Callable[[Actor, UUID, str, UUID, Mapping[str, Any]], None]
AdjuntarDato = Callable[[Actor, UUID, UUID, str, Mapping[str, Any]], None]
SumarDiasHabiles = Callable[[datetime, int], datetime]


def verificar_docente(personal: PersonalDocente, cuenta: CuentaDocente) -> DocenteVerificado:
    situacion = personal.situacion(cuenta.dni)
    if situacion is None:
        raise ReglaNegocioViolada(
            f"{cuenta.nombre} no figura en el servicio de personal docente.",
            codigo="DOCENTE_NO_REGISTRADO",
        )
    return DocenteVerificado(
        cuenta.usuario_id,
        cuenta.dni,
        cuenta.nombre,
        situacion.condicion,
        situacion.categoria,
        situacion.antiguedad_anios,
        situacion.activo,
    )


def _sustentacion_subproceso(subprocesos: list[SubprocesoDatos]) -> SubprocesoDatos:
    abierto = next((s for s in subprocesos if s.tipo == "SUSTENTACION" and s.abierto), None)
    if abierto is None:
        raise TransicionNoPermitida(
            "El expediente no tiene la sustentación en curso.", codigo="TRANSICION_NO_PERMITIDA"
        )
    return abierto


# --- Proyecto ---------------------------------------------------------------------------------


class IniciarTitulacion:
    def __init__(
        self,
        repo: RepositorioTitulacion,
        registro_academico: RegistroAcademico,
        personal: PersonalDocente,
        crear_expediente: CrearExpediente,
        abrir_subproceso: AbrirSubproceso,
        adjuntar_dato: AdjuntarDato | None = None,
    ) -> None:
        self.repo = repo
        self.registro_academico = registro_academico
        self.personal = personal
        self.crear_expediente = crear_expediente
        self.abrir_subproceso = abrir_subproceso
        self.adjuntar_dato = adjuntar_dato

    def ejecutar(self, actor: Actor, datos: NuevoProyecto) -> ExpedienteDatos:
        if actor.rol != Rol.ESTUDIANTE.value or not puede(
            actor.asignacion, Accion.CREAR_EXPEDIENTE
        ):
            raise AccesoDenegado("Solo un estudiante registra su proyecto de tesis.")
        for campo in ("titulo", "linea_investigacion"):
            if not str(getattr(datos, campo)).strip():
                raise ReglaNegocioViolada(
                    "Complete los datos del proyecto.",
                    codigo="DATOS_INVALIDOS",
                    campos={campo: ["Obligatorio."]},
                )
        if datos.enfoque not in ("CUALITATIVO", "CUANTITATIVO", "MIXTO"):
            raise ReglaNegocioViolada(
                "El enfoque debe ser cualitativo, cuantitativo o mixto (Art. 14).",
                codigo="DATOS_INVALIDOS",
                campos={"enfoque": ["Valor no válido."]},
            )
        with self.repo.transaccion():
            ficha = self.repo.ficha(actor.usuario_id)
            if ficha is None:
                raise ReglaNegocioViolada(
                    "Su cuenta no tiene ficha de estudiante.", codigo="FICHA_ESTUDIANTE_REQUERIDA"
                )
            integrantes = [ficha]
            codigo2 = datos.segundo_integrante_codigo.strip()
            if codigo2:
                otro = self.repo.ficha_por_codigo(codigo2)
                if otro is None or otro.usuario_id == ficha.usuario_id:
                    raise ReglaNegocioViolada(
                        "El código del segundo integrante no corresponde a otro estudiante.",
                        codigo="DATOS_INVALIDOS",
                        campos={"segundo_integrante_codigo": ["Código no válido."]},
                    )
                if otro.escuela_id != ficha.escuela_id:
                    raise ReglaNegocioViolada(
                        "Ambos integrantes deben pertenecer a la misma Escuela Profesional.",
                        codigo="DATOS_INVALIDOS",
                        campos={"segundo_integrante_codigo": ["Otra escuela."]},
                    )
                integrantes.append(otro)
            validar_integrantes(len(integrantes), ficha.permite_tesis_grupal)
            for integrante in sorted(integrantes, key=lambda i: str(i.usuario_id)):
                self.repo.bloquear_cuenta(integrante.usuario_id)
                if self.repo.titulacion_en_curso(integrante.usuario_id):
                    raise Conflicto(
                        f"El estudiante {integrante.codigo} ya tiene un trámite de titulación "
                        "en curso.",
                        codigo="TITULACION_EN_CURSO",
                    )
            constancias = {}
            for integrante in integrantes:
                situacion = self.registro_academico.situacion(integrante.codigo)
                if situacion is None:
                    raise ReglaNegocioViolada(
                        f"El código {integrante.codigo} no figura en el registro académico.",
                        codigo="ESTUDIANTE_NO_REGISTRADO",
                    )
                if not situacion.bachiller_obtenido:
                    raise ReglaNegocioViolada(
                        f"El estudiante {integrante.codigo} no tiene el grado de bachiller "
                        "según el registro académico; es requisito del proyecto (FR-012).",
                        codigo="GRADO_BACHILLER_REQUERIDO",
                        campos={"integrantes": [f"{integrante.codigo}: sin grado de bachiller."]},
                    )
                constancias[integrante.codigo] = {"bachiller_obtenido": True}
            cuenta = self.repo.docente(datos.asesor_id)
            if cuenta is None:
                raise ReglaNegocioViolada(
                    "El asesor propuesto no es un docente registrado.",
                    codigo="DATOS_INVALIDOS",
                    campos={"asesor_id": ["Docente no válido."]},
                )
            asesor = verificar_docente(self.personal, cuenta)
            if not puede_ser_asesor(asesor):
                raise ReglaNegocioViolada(
                    f"{asesor.nombre} no cumple el perfil de asesor: debe ser docente nombrado, "
                    "o contratado con dos años o más de antigüedad (Art. 15 b, 32).",
                    codigo="ASESOR_SIN_PERFIL",
                    campos={"asesor_id": ["Sin perfil de asesor."]},
                )
            expediente = self.crear_expediente(
                actor, PROCEDIMIENTO, ficha.escuela_id, [i.usuario_id for i in integrantes]
            )
            self.repo.guardar_proyecto(
                expediente.id,
                {
                    "titulo": datos.titulo.strip(),
                    "linea_investigacion": datos.linea_investigacion.strip(),
                    "enfoque": datos.enfoque,
                    "asesor_id": asesor.usuario_id,
                    "coasesor": dict(datos.coasesor) if datos.coasesor else None,
                    "verificacion_docente": {"asesor": asesor.constancia()},
                    "verificacion_bachiller": constancias,
                },
            )
            self.abrir_subproceso(actor, expediente.id, "PROYECTO")
            if self.adjuntar_dato is not None:
                # Art. 15 b): los datos del asesor ya se registraron con la propuesta.
                proyecto = next(
                    s for s in self.repo.subprocesos(expediente.id) if s.tipo == "PROYECTO"
                )
                verificacion = {k: v for k, v in asesor.constancia().items() if k != "dni"}
                self.adjuntar_dato(
                    actor, expediente.id, proyecto.id, "PROY_DATOS_ASESOR",
                    {"valor": f"{asesor.nombre} ({asesor.condicion}, {asesor.categoria}, "
                              f"{asesor.antiguedad_anios} años)",
                     "asesor_id": str(asesor.usuario_id), "verificacion": verificacion},
                )
            return expediente


class SugerirPresidente:
    def __init__(self, repo: RepositorioTitulacion, personal: PersonalDocente) -> None:
        self.repo = repo
        self.personal = personal

    def ejecutar(self, miembros: Sequence[UUID]) -> UUID | None:
        verificados = []
        for usuario_id in miembros:
            cuenta = self.repo.docente(usuario_id)
            if cuenta is not None:
                verificados.append(verificar_docente(self.personal, cuenta))
        sugerido = presidente_sugerido(verificados)
        return sugerido.usuario_id if sugerido else None


# --- Sustentación -----------------------------------------------------------------------------


class CasoSustentacion:
    def __init__(
        self,
        repo: RepositorioTitulacion,
        ahora: Callable[[], datetime],
        auditar: Auditar,
        aplicar_transicion: AplicarTransicion,
        sumar_dias_habiles: SumarDiasHabiles,
    ) -> None:
        self.repo = repo
        self.ahora = ahora
        self.auditar = auditar
        self.aplicar_transicion = aplicar_transicion
        self.sumar_dias_habiles = sumar_dias_habiles

    def _exigir_rol(self, actor: Actor, roles: set[Rol], expediente_id: UUID) -> None:
        ambito = self.repo.ambito(expediente_id)
        if ambito is None:
            raise NoEncontrado("El expediente no existe.")
        if actor.rol not in {r.value for r in roles} or not puede(
            actor.asignacion, Accion.CONSULTAR_EXPEDIENTE, ambito
        ):
            raise AccesoDenegado("Su rol activo no puede realizar esta acción en este expediente.")

    def _obtener(self, sustentacion_id: UUID) -> SustentacionDatos:
        sustentacion = self.repo.sustentacion(sustentacion_id, bloquear=True)
        if sustentacion is None:
            raise NoEncontrado("La sustentación no existe.")
        return sustentacion

    def _miembro(self, actor: Actor, expediente_id: UUID) -> MiembroDatos:
        miembro = next(
            (
                m
                for m in self.repo.miembros_vigentes(expediente_id)
                if m.docente_id == actor.usuario_id
            ),
            None,
        )
        if actor.rol != Rol.JURADO.value or miembro is None:
            raise AccesoDenegado("Solo un miembro vigente del jurado puede hacerlo.")
        return miembro

    def _resultado(self, sustentacion_id: UUID, avisos: list[str]) -> SustentacionResultado:
        datos = self.repo.sustentacion(sustentacion_id)
        assert datos is not None
        return SustentacionResultado(datos, avisos)


class ProgramarSustentacion(CasoSustentacion):
    """El Decano programa la sustentación (Art. 28, 36). Si el primer intento fue desaprobado,
    la nueva fecha debe estar dentro de los tres meses siguientes (Art. 45)."""

    def ejecutar(
        self,
        actor: Actor,
        expediente_id: UUID,
        fecha_hora: datetime,
        lugar: str,
        preside_id: UUID,
    ) -> SustentacionResultado:
        if not lugar.strip():
            raise ReglaNegocioViolada(
                "Indique el lugar.", codigo="DATOS_INVALIDOS", campos={"lugar": ["Obligatorio."]}
            )
        with self.repo.transaccion():
            self._exigir_rol(actor, {Rol.DECANO}, expediente_id)
            ahora = self.ahora()
            if fecha_hora <= ahora:
                raise ReglaNegocioViolada(
                    "La fecha de sustentación debe ser futura.",
                    codigo="DATOS_INVALIDOS",
                    campos={"fecha_hora": ["Fecha pasada."]},
                )
            subproceso = _sustentacion_subproceso(self.repo.subprocesos(expediente_id))
            previas = self.repo.sustentaciones(expediente_id)
            if subproceso.estado == "POR_PROGRAMAR" and not previas:
                intento, accion = 1, PROGRAMAR
            elif subproceso.estado == "DESAPROBADO" and len(previas) == 1:
                intento, accion = 2, REPROGRAMAR
                limite = _sumar_meses(previas[0].fecha_hora, 3)
                if fecha_hora > limite:
                    raise ReglaNegocioViolada(
                        "La nueva sustentación debe realizarse dentro de los tres meses "
                        "siguientes a la primera (Art. 45).",
                        codigo="FECHA_FUERA_DE_PLAZO",
                        campos={"fecha_hora": [f"Hasta el {limite:%d/%m/%Y}."]},
                    )
            else:
                raise TransicionNoPermitida(
                    "La sustentación no está por programar en este momento."
                )
            sustentacion_id = self.repo.crear_sustentacion(
                expediente_id, intento, fecha_hora, lugar.strip(), preside_id, ahora
            )
            self.aplicar_transicion(
                actor,
                expediente_id,
                accion,
                subproceso.id,
                {
                    "sustentacion_id": str(sustentacion_id),
                    "intento": intento,
                    "fecha_hora": fecha_hora.isoformat(),
                },
            )
            avisos = cal.advertencias_programacion(
                fecha_hora, ahora, self.sumar_dias_habiles(ahora, 7)
            )
            return self._resultado(sustentacion_id, avisos)


class PublicarSustentacion(CasoSustentacion):
    def ejecutar(self, actor: Actor, sustentacion_id: UUID) -> SustentacionResultado:
        with self.repo.transaccion():
            sustentacion = self._obtener(sustentacion_id)
            self._exigir_rol(
                actor, {Rol.DECANO, Rol.PERSONAL_ADMINISTRATIVO}, sustentacion.expediente_id
            )
            if sustentacion.estado != "PROGRAMADA":
                raise TransicionNoPermitida("Solo se publica una sustentación programada.")
            ahora = self.ahora()
            self.repo.actualizar_sustentacion(sustentacion_id, publicada_en=ahora)
            avisos = []
            if sustentacion.fecha_hora - ahora < timedelta(hours=cal.HORAS_PUBLICACION):
                avisos.append(
                    "La publicación se registra con menos de 48 horas de anticipación (Art. 35)."
                )
            self.auditar(
                actor,
                "SUSTENTACION_PUBLICADA",
                sustentacion.expediente_id,
                {"sustentacion_id": str(sustentacion_id), "advertencias": avisos},
            )
            return self._resultado(sustentacion_id, avisos)


class SuspenderSustentacion(CasoSustentacion):
    """Inasistencia justificada: se reprograma dentro de las 48 horas siguientes (Art. 37)."""

    def ejecutar(
        self, actor: Actor, sustentacion_id: UUID, motivo: str, nueva_fecha_hora: datetime
    ) -> SustentacionResultado:
        if not motivo.strip():
            raise ReglaNegocioViolada(
                "Indique el motivo.", codigo="DATOS_INVALIDOS", campos={"motivo": ["Obligatorio."]}
            )
        with self.repo.transaccion():
            sustentacion = self._obtener(sustentacion_id)
            self._exigir_rol(actor, {Rol.DECANO}, sustentacion.expediente_id)
            if sustentacion.estado != "PROGRAMADA" or self.repo.calificaciones(sustentacion_id):
                raise TransicionNoPermitida(
                    "Solo se suspende una sustentación programada y aún sin calificaciones."
                )
            limite = sustentacion.fecha_hora + timedelta(hours=cal.HORAS_REPROGRAMACION)
            if not sustentacion.fecha_hora < nueva_fecha_hora <= limite:
                raise ReglaNegocioViolada(
                    "La nueva fecha debe estar dentro de las 48 horas siguientes (Art. 37).",
                    codigo="DATOS_INVALIDOS",
                    campos={"nueva_fecha_hora": [f"Hasta el {limite:%d/%m/%Y %H:%M}."]},
                )
            self.repo.actualizar_sustentacion(
                sustentacion_id, fecha_hora=nueva_fecha_hora, publicada_en=None
            )
            self.auditar(
                actor,
                "SUSTENTACION_SUSPENDIDA",
                sustentacion.expediente_id,
                {
                    "sustentacion_id": str(sustentacion_id),
                    "motivo": motivo.strip(),
                    "fecha_anterior": sustentacion.fecha_hora.isoformat(),
                    "nueva_fecha_hora": nueva_fecha_hora.isoformat(),
                },
            )
            return self._resultado(sustentacion_id, [])


class CalificarSustentacion(CasoSustentacion):
    """Cada miembro vigente del jurado registra su nota (Art. 41); puede corregirla hasta el
    cierre."""

    def ejecutar(self, actor: Actor, sustentacion_id: UUID, nota: int) -> SustentacionResultado:
        cal.validar_nota(nota)
        with self.repo.transaccion():
            sustentacion = self._obtener(sustentacion_id)
            miembro = self._miembro(actor, sustentacion.expediente_id)
            if sustentacion.estado != "PROGRAMADA":
                raise TransicionNoPermitida("La calificación de esta sustentación ya se cerró.")
            ahora = self.ahora()
            cal.exigir_sustentacion_realizada(sustentacion.fecha_hora, ahora)
            self.repo.guardar_calificacion(sustentacion_id, miembro.id, nota, ahora)
            self.auditar(
                actor,
                "CALIFICACION_REGISTRADA",
                sustentacion.expediente_id,
                {"sustentacion_id": str(sustentacion_id), "miembro_id": str(miembro.id)},
            )
            return self._resultado(sustentacion_id, [])


class CerrarCalificacion(CasoSustentacion):
    """El presidente del jurado cierra: nota final, resultado y estado del subproceso (Art. 42–45).
    La nota de cada miembro no se registra en la auditoría."""

    def ejecutar(
        self, actor: Actor, sustentacion_id: UUID, con_observaciones: bool
    ) -> SustentacionResultado:
        with self.repo.transaccion():
            sustentacion = self._obtener(sustentacion_id)
            miembro = self._miembro(actor, sustentacion.expediente_id)
            if miembro.cargo != "PRESIDENTE":
                raise AccesoDenegado("Solo el presidente del jurado cierra la calificación.")
            if sustentacion.estado != "PROGRAMADA":
                raise TransicionNoPermitida("La calificación de esta sustentación ya se cerró.")
            ahora = self.ahora()
            cal.exigir_sustentacion_realizada(sustentacion.fecha_hora, ahora)
            vigentes = self.repo.miembros_vigentes(sustentacion.expediente_id)
            notas = self.repo.calificaciones(sustentacion_id)
            faltan = [m.nombre for m in vigentes if m.id not in notas]
            if faltan:
                raise Conflicto(
                    "Faltan las calificaciones de: " + ", ".join(faltan) + ".",
                    codigo="CALIFICACIONES_INCOMPLETAS",
                )
            final = cal.nota_final([notas[m.id] for m in vigentes])
            resultado = cal.resultado(final)
            observaciones = con_observaciones and resultado != "DESAPROBADO"
            estado = cal.estado_tras_calificar(resultado, observaciones, sustentacion.intento)
            self.repo.actualizar_sustentacion(
                sustentacion_id,
                estado="REALIZADA",
                nota_final=final,
                resultado=resultado,
                con_observaciones=observaciones,
                cerrada_en=ahora,
            )
            subproceso = _sustentacion_subproceso(self.repo.subprocesos(sustentacion.expediente_id))
            self.aplicar_transicion(
                actor,
                sustentacion.expediente_id,
                RESULTADO[estado],
                subproceso.id,
                {
                    "sustentacion_id": str(sustentacion_id),
                    "nota_final": final,
                    "resultado": resultado,
                    "con_observaciones": observaciones,
                },
            )
            return self._resultado(sustentacion_id, [])


# --- Trámite de título ------------------------------------------------------------------------


class IniciarTramiteTitulo:
    """Precarga en el trámite de título del integrante autenticado los requisitos ya conocidos
    (US6, escenario 1): grado de bachiller verificado en el registro académico, acta de
    sustentación y URL del repositorio. El trámite sigue en BORRADOR.

    La resolución del Art. 73 f) ("Resolución de Consejo de Facultad que apruebe la tesis") no se
    precarga: no consta que equivalga al acto resolutivo que aprueba la sustentación. La consigna
    el titulando y queda pendiente de validación (spec, aspecto 18)."""

    def __init__(
        self,
        repo: RepositorioTitulacion,
        registro_academico: RegistroAcademico,
        adjuntar_dato: AdjuntarDato,
        ahora: Callable[[], datetime],
    ) -> None:
        self.repo = repo
        self.registro_academico = registro_academico
        self.adjuntar_dato = adjuntar_dato
        self.ahora = ahora

    def ejecutar(self, actor: Actor, expediente_id: UUID) -> list[str]:
        if actor.rol != Rol.ESTUDIANTE.value:
            raise AccesoDenegado("Solo el titulando inicia su trámite de título.")
        with self.repo.transaccion():
            ambito = self.repo.ambito(expediente_id)
            if ambito is None or not puede(actor.asignacion, Accion.ENVIAR_EXPEDIENTE, ambito):
                raise AccesoDenegado("No es integrante de este expediente.")
            subproceso = next(
                (
                    s
                    for s in self.repo.subprocesos(expediente_id)
                    if s.tipo == "TRAMITE_TITULO" and s.integrante_usuario_id == actor.usuario_id
                ),
                None,
            )
            if subproceso is None:
                raise Conflicto(
                    "La sustentación aún no concluye: el trámite de título se habilita con el "
                    "acto resolutivo de aprobación de la sustentación.",
                    codigo="SUSTENTACION_NO_CONCLUIDA",
                )
            if subproceso.estado != "BORRADOR":
                raise Conflicto(
                    "Su trámite de título ya fue enviado.", codigo="TRANSICION_NO_PERMITIDA"
                )
            presentes = self.repo.requisitos_presentados(subproceso.id)
            precargados: list[str] = []

            def precargar(codigo: str, datos: Mapping[str, Any]) -> None:
                if codigo not in presentes:
                    self.adjuntar_dato(actor, expediente_id, subproceso.id, codigo, datos)
                    precargados.append(codigo)

            ficha = self.repo.ficha(actor.usuario_id)
            situacion = self.registro_academico.situacion(ficha.codigo) if ficha else None
            if situacion is not None and situacion.bachiller_obtenido:
                precargar(
                    "TIT_GRADO_BACHILLER",
                    {
                        "valor": "Grado de bachiller verificado en el registro académico",
                        "verificado_en": self.ahora().isoformat(),
                    },
                )
            aprobada = next(
                (
                    s
                    for s in reversed(self.repo.sustentaciones(expediente_id))
                    if s.nota_final is not None and s.resultado != "DESAPROBADO"
                ),
                None,
            )
            if aprobada is not None:
                precargar(
                    "TIT_ACTA_SUSTENTACION",
                    {
                        "valor": f"Sustentación del {aprobada.fecha_hora:%d/%m/%Y}: nota "
                        f"{aprobada.nota_final}, {aprobada.resultado}",
                        "sustentacion_id": str(aprobada.id),
                    },
                )
            url = self.repo.url_repositorio(expediente_id)
            if url:
                precargar("TIT_URL_REPOSITORIO", {"valor": url})
            return precargados


def _sumar_meses(fecha: datetime, meses: int) -> datetime:
    mes = fecha.month - 1 + meses
    anio, mes = fecha.year + mes // 12, mes % 12 + 1
    dias = [
        31,
        29 if anio % 4 == 0 and (anio % 100 != 0 or anio % 400 == 0) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ]
    return fecha.replace(year=anio, month=mes, day=min(fecha.day, dias[mes - 1]))
