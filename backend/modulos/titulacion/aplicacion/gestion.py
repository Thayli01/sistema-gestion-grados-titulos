"""Solicitudes de cambio, retiro de integrante y originalidad (T106, T107; FR-015, FR-022).

Base normativa (RCU N.° 3403-2024-UNSCH-CU):
- Art. 18: de existir problemas con el jurado revisor, el tesista puede solicitar al decano el
  cambio de miembros del jurado, con la debida justificación.
- Art. 33: el asesor puede renunciar a la asesoría, o el tesista o tesistas pueden solicitar el
  cambio de asesor; se resuelve mediante un acto resolutivo.
- Art. 23: las situaciones contrarias al cronograma las resuelve la facultad de procedencia.
- Art. 21: la originalidad se sujeta al Reglamento de originalidad (no disponible, aspecto 19).

Reglas que este módulo **no** aplica, porque el reglamento no las establece:
- Ninguna solicitud cambia por sí misma al asesor ni al jurado: el cambio solo se aplica con la
  decisión RESOLUCION_CAMBIO y su acto resolutivo (`ResolucionCambio`, que usa el manejador).
- El retiro de un integrante no decide la continuidad: no modifica integrantes, subprocesos ni
  estados, y no crea ni cierra expedientes.
- El porcentaje de similitud no se califica (no hay umbral disponible) y no bloquea el trámite.
"""

from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, BinaryIO, Protocol
from uuid import UUID

from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    NoEncontrado,
    ReglaNegocioViolada,
    ServicioExternoNoDisponible,
    TransicionNoPermitida,
)
from modulos.expedientes.aplicacion.puertos import Actor
from modulos.identidad.dominio.permisos import Accion, AmbitoExpediente, Rol, puede
from modulos.integraciones.aplicacion.puertos import Originalidad, PersonalDocente

from ..dominio import procedimiento as p
from ..proyecto.dominio.reglas import DocenteVerificado, puede_ser_asesor, validar_jurado
from .casos_uso import Auditar, CuentaDocente, MiembroDatos, verificar_docente

JUSTIFICACION_MINIMA = 20  # contracts/api-sistema.yaml (minLength)
TIPOS_CAMBIO = frozenset({"ASESOR", "MIEMBRO_JURADO"})
# Fases en que hay asesor y jurado que cambiar: proyecto enviado, ejecución y sustentación.
FASES_CAMBIO = frozenset({p.EN_PROYECTO, p.EN_EJECUCION, p.EN_SUSTENTACION})
CLASES_EMITIDAS = frozenset({"DICTAMEN", "ACTO_ADMINISTRATIVO", "RESOLUCION", "ACTA"})
# Trabajo analizado → requisito cuyo documento se envía al servicio (Art. 15 a, 24 b).
DOCUMENTO_DEL_TRABAJO = {"PROYECTO_TESIS": "PROY_DOCUMENTO", "TESIS": "TES_DOCUMENTO"}
NOMBRE_TRABAJO = {"PROYECTO_TESIS": "del proyecto de tesis", "TESIS": "de la tesis"}

# --- Datos ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class IntegranteGestion:
    id: UUID
    usuario_id: UUID
    nombre: str


@dataclass(frozen=True)
class ExpedienteGestion:
    id: UUID
    codigo: str
    estado: str
    facultad_id: int
    escuela_id: int
    integrantes: tuple[IntegranteGestion, ...]
    asesor_id: UUID | None
    jurado_nominado: bool
    justificacion_contratados: str = ""


@dataclass(frozen=True)
class SolicitudDatos:
    id: UUID
    expediente_id: UUID
    tipo: str
    miembro_id: UUID | None
    miembro_nombre: str
    solicitante_id: UUID
    solicitante_nombre: str
    rol_solicitante: str
    justificacion: str
    estado: str
    creada_en: datetime
    resolucion_id: UUID | None
    reemplazo_nombre: str
    resuelta_en: datetime | None


@dataclass(frozen=True)
class RetiroDatos:
    id: UUID
    expediente_id: UUID
    integrante_id: UUID
    integrante_nombre: str
    motivo: str
    sustento_id: UUID | None
    registrado_en: datetime
    rol_activo: str
    estado: str
    resolucion_id: UUID | None
    resolucion_numero: str
    resolucion_fecha: date | None


@dataclass(frozen=True)
class DocumentoGestion:
    id: UUID
    expediente_id: UUID
    clase: str
    numero: str
    fecha_emision: date | None
    tipo_requisito: str
    vigente: bool
    verificacion_externa: str


# --- Puertos ----------------------------------------------------------------------------------


class RepositorioGestion(Protocol):
    def transaccion(self) -> AbstractContextManager[None]: ...

    def bloquear_expediente(self, expediente_id: UUID) -> ExpedienteGestion | None: ...

    def ambito(self, expediente_id: UUID) -> AmbitoExpediente | None: ...

    def miembros_vigentes(self, expediente_id: UUID) -> list[MiembroDatos]: ...

    def docente(self, usuario_id: UUID) -> CuentaDocente | None: ...

    def solicitudes(self, expediente_id: UUID) -> list[SolicitudDatos]: ...

    def solicitud(self, solicitud_id: UUID, *, bloquear: bool = False) -> SolicitudDatos | None: ...

    def crear_solicitud(
        self, expediente_id: UUID, tipo: str, miembro_id: UUID | None, actor: Actor,
        justificacion: str, ahora: datetime,
    ) -> UUID: ...

    def resolver_solicitud(
        self, solicitud_id: UUID, estado: str, documento_id: UUID, decision_id: UUID,
        reemplazo_id: UUID | None, ahora: datetime,
    ) -> None: ...

    def cambiar_asesor(self, expediente_id: UUID, nuevo: DocenteVerificado) -> None: ...

    def reemplazar_miembro(
        self, miembro_id: UUID, nuevo: DocenteVerificado, justificacion_contratados: str
    ) -> None: ...

    def retiros(self, expediente_id: UUID) -> list[RetiroDatos]: ...

    def retiro(self, retiro_id: UUID) -> RetiroDatos | None: ...

    def crear_retiro(
        self, expediente_id: UUID, integrante_id: UUID, motivo: str, sustento_id: UUID | None,
        actor: Actor, ahora: datetime,
    ) -> UUID: ...

    def registrar_resolucion_retiro(
        self, retiro_id: UUID, documento_id: UUID, ahora: datetime
    ) -> None: ...

    def guardar_sustento(
        self, expediente_id: UUID, contenido: BinaryIO, nombre: str, actor: Actor
    ) -> UUID: ...

    def documento(self, documento_id: UUID) -> DocumentoGestion | None: ...

    def contenido(self, documento_id: UUID) -> tuple[bytes, str]: ...

    def marcar_verificacion(self, documento_id: UUID, estado: str) -> None: ...

    def guardar_originalidad(
        self, expediente_id: UUID, trabajo: str, resultado: Mapping[str, Any]
    ) -> None: ...

    def responsables(self, rol: str, facultad_id: int, escuela_id: int) -> list[UUID]: ...


# Destinatarios, tipo, mensaje, expediente y quién actúa (no se notifica a sí mismo).
Notificar = Callable[[Sequence[UUID], str, str, UUID, UUID | None], None]

# --- Utilidades -------------------------------------------------------------------------------


def _exigir_ambito(
    repo: RepositorioGestion, actor: Actor, expediente_id: UUID, roles: set[Rol]
) -> AmbitoExpediente:
    ambito = repo.ambito(expediente_id)
    if ambito is None:
        raise NoEncontrado("El expediente no existe.")
    if not puede(actor.asignacion, Accion.CONSULTAR_EXPEDIENTE, ambito):
        raise AccesoDenegado("No tiene acceso a este expediente.")
    if actor.rol not in {r.value for r in roles}:
        raise AccesoDenegado("Su rol activo no puede realizar esta acción.")
    return ambito


def _bloquear(repo: RepositorioGestion, expediente_id: UUID) -> ExpedienteGestion:
    expediente = repo.bloquear_expediente(expediente_id)
    if expediente is None:
        raise NoEncontrado("El expediente no existe.")
    return expediente


def _texto_obligatorio(valor: str, campo: str, minimo: int) -> str:
    valor = valor.strip()
    if len(valor) < minimo:
        raise ReglaNegocioViolada(
            f"Escriba al menos {minimo} caracteres.",
            codigo="DATOS_INVALIDOS",
            campos={campo: [f"Mínimo {minimo} caracteres."]},
        )
    return valor


def _documento_emitido(
    repo: RepositorioGestion, documento_id: UUID, expediente_id: UUID
) -> DocumentoGestion:
    documento = repo.documento(documento_id)
    if (
        documento is None
        or documento.expediente_id != expediente_id
        or documento.clase not in CLASES_EMITIDAS
        or not documento.numero
        or documento.fecha_emision is None
    ):
        raise ReglaNegocioViolada(
            "El documento debe ser un documento emitido del expediente, con número y fecha.",
            codigo="DOCUMENTO_DECISION_INVALIDO",
            campos={"documento_id": ["Documento no válido."]},
        )
    return documento


def _participantes(expediente: ExpedienteGestion) -> list[UUID]:
    """Integrantes y asesor del expediente."""
    ids = [i.usuario_id for i in expediente.integrantes]
    if expediente.asesor_id is not None:
        ids.append(expediente.asesor_id)
    return ids


# --- Solicitudes de cambio (FR-022; Art. 18, 33) ----------------------------------------------


class SolicitarCambio:
    """El tesista solicita el cambio de asesor o de un miembro del jurado (Art. 18, 33); el
    asesor puede pedir el cambio de asesor, es decir, renunciar (Art. 33). Solo se registra."""

    def __init__(
        self, repo: RepositorioGestion, ahora: Callable[[], datetime], auditar: Auditar,
        notificar: Notificar,
    ) -> None:
        self.repo, self.ahora, self.auditar, self.notificar = repo, ahora, auditar, notificar

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, tipo: str, miembro_id: UUID | None,
        justificacion: str,
    ) -> SolicitudDatos:
        if tipo not in TIPOS_CAMBIO:
            raise ReglaNegocioViolada(
                "Indique si solicita el cambio del asesor o de un miembro del jurado.",
                codigo="DATOS_INVALIDOS", campos={"tipo": ["Valor no válido."]},
            )
        justificacion = _texto_obligatorio(justificacion, "justificacion", JUSTIFICACION_MINIMA)
        with self.repo.transaccion():
            _exigir_ambito(self.repo, actor, expediente_id, {Rol.ESTUDIANTE, Rol.ASESOR})
            if actor.rol == Rol.ASESOR.value and tipo != "ASESOR":
                raise AccesoDenegado(
                    "El asesor solo puede solicitar el cambio de asesor o renunciar (Art. 33)."
                )
            expediente = _bloquear(self.repo, expediente_id)
            if expediente.estado not in FASES_CAMBIO:
                raise TransicionNoPermitida(
                    "El cambio se solicita mientras el proyecto, la ejecución o la sustentación "
                    "están en curso."
                )
            pendientes = [
                s for s in self.repo.solicitudes(expediente_id) if s.estado == "PENDIENTE"
            ]
            if tipo == "ASESOR":
                miembro_id = None
                if any(s.tipo == "ASESOR" for s in pendientes):
                    raise Conflicto(
                        "Ya hay una solicitud de cambio de asesor pendiente de resolución.",
                        codigo="SOLICITUD_CAMBIO_DUPLICADA",
                    )
            else:
                miembro = self._miembro(expediente_id, miembro_id)
                if any(s.miembro_id == miembro.id for s in pendientes):
                    raise Conflicto(
                        "Ya hay una solicitud pendiente para ese miembro del jurado.",
                        codigo="SOLICITUD_CAMBIO_DUPLICADA",
                    )
            solicitud_id = self.repo.crear_solicitud(
                expediente_id, tipo, miembro_id, actor, justificacion, self.ahora()
            )
            self.auditar(
                actor, "SOLICITUD_CAMBIO_REGISTRADA", expediente_id,
                {"tipo": tipo, "solicitud_cambio_id": str(solicitud_id)},
            )
            que = "de asesor" if tipo == "ASESOR" else "de un miembro del jurado revisor"
            decanos = self.repo.responsables(
                Rol.DECANO.value, expediente.facultad_id, expediente.escuela_id
            )
            self.notificar(
                [*decanos, *_participantes(expediente)], "SOLICITUD_CAMBIO",
                f"Se registró una solicitud de cambio {que} en el expediente "
                f"{expediente.codigo}. Se resuelve con el acto resolutivo (Art. 18, 33).",
                expediente_id, actor.usuario_id,
            )
            solicitud = self.repo.solicitud(solicitud_id)
            assert solicitud is not None
            return solicitud

    def _miembro(self, expediente_id: UUID, miembro_id: UUID | None) -> MiembroDatos:
        miembro = next(
            (m for m in self.repo.miembros_vigentes(expediente_id) if m.id == miembro_id), None
        )
        if miembro is None:
            raise ReglaNegocioViolada(
                "Elija un miembro vigente del jurado revisor.",
                codigo="DATOS_INVALIDOS", campos={"miembro_id": ["Miembro no válido."]},
            )
        if miembro.es_asesor:
            raise ReglaNegocioViolada(
                "El asesor integra el jurado como asesor: solicite el cambio de asesor.",
                codigo="DATOS_INVALIDOS", campos={"miembro_id": ["Es el asesor."]},
            )
        return miembro


@dataclass(frozen=True)
class CambioValidado:
    solicitud: SolicitudDatos
    nuevo: DocenteVerificado | None
    miembro_reemplazado: UUID | None
    justificacion_contratados: str


class ResolucionCambio:
    """Lógica de la decisión RESOLUCION_CAMBIO (la invoca su `ManejadorDecision`, dentro de la
    transacción de `RegistrarDecision`, con el expediente ya bloqueado). Favorable: designa al
    docente que indica el acto resolutivo, verificado en el servicio de personal docente.
    Desfavorable: solo cierra la solicitud."""

    def __init__(
        self, repo: RepositorioGestion, personal: PersonalDocente, ahora: Callable[[], datetime],
        notificar: Notificar,
    ) -> None:
        self.repo, self.personal, self.ahora, self.notificar = repo, personal, ahora, notificar

    def validar(
        self, expediente_id: UUID, resultado: str, campos: Mapping[str, Any]
    ) -> CambioValidado:
        solicitud = self.repo.solicitud(_uuid(campos.get("solicitud_cambio_id")), bloquear=True)
        if solicitud is None or solicitud.expediente_id != expediente_id:
            raise ReglaNegocioViolada(
                "La solicitud de cambio no pertenece a este expediente.",
                codigo="DATOS_INVALIDOS", campos={"solicitud_cambio_id": ["No válida."]},
            )
        if solicitud.estado != "PENDIENTE":
            raise Conflicto(
                "La solicitud de cambio ya fue resuelta.", codigo="SOLICITUD_CAMBIO_RESUELTA"
            )
        justificacion = str(campos.get("justificacion_contratados") or "").strip()
        if resultado != "FAVORABLE":
            return CambioValidado(solicitud, None, None, justificacion)
        cuenta = self.repo.docente(_uuid(campos.get("nuevo_docente_id")))
        if cuenta is None:
            raise ReglaNegocioViolada(
                "Indique el docente que designa el acto resolutivo.",
                codigo="DATOS_INVALIDOS", campos={"nuevo_docente_id": ["Docente no válido."]},
            )
        nuevo = verificar_docente(self.personal, cuenta)
        expediente = _bloquear(self.repo, expediente_id)
        miembros = self.repo.miembros_vigentes(expediente_id)
        justificacion = justificacion or expediente.justificacion_contratados
        if solicitud.tipo == "ASESOR":
            if nuevo.usuario_id == expediente.asesor_id:
                raise ReglaNegocioViolada(
                    "El docente indicado ya es el asesor.", codigo="DATOS_INVALIDOS",
                    campos={"nuevo_docente_id": ["Ya es el asesor."]},
                )
            if not puede_ser_asesor(nuevo):
                raise ReglaNegocioViolada(
                    "El docente no cumple el perfil de asesor: nombrado, o contratado con dos "
                    "años o más (Art. 15 b, 32).",
                    codigo="ASESOR_NO_CUMPLE_PERFIL",
                    campos={"nuevo_docente_id": ["No cumple el perfil."]},
                )
            reemplazado = next((m for m in miembros if m.es_asesor), None)
        else:
            reemplazado = next((m for m in miembros if m.id == solicitud.miembro_id), None)
            if reemplazado is None:
                raise Conflicto(
                    "El miembro del jurado ya no está vigente.", codigo="TRANSICION_NO_PERMITIDA"
                )
        if reemplazado is not None:
            self._validar_jurado(miembros, reemplazado, nuevo, expediente, justificacion)
        return CambioValidado(
            solicitud, nuevo, reemplazado.id if reemplazado else None, justificacion
        )

    def _validar_jurado(
        self, miembros: list[MiembroDatos], reemplazado: MiembroDatos, nuevo: DocenteVerificado,
        expediente: ExpedienteGestion, justificacion: str,
    ) -> None:
        """El jurado resultante debe seguir cumpliendo el Art. 16 y el Art. 20."""
        verificados = []
        for m in miembros:
            if m.id == reemplazado.id:
                verificados.append(nuevo)
                continue
            cuenta = self.repo.docente(m.docente_id)
            assert cuenta is not None
            verificados.append(verificar_docente(self.personal, cuenta))
        presidente = next(m for m in miembros if m.cargo == "PRESIDENTE")
        presidente_id = (
            nuevo.usuario_id if presidente.id == reemplazado.id else presidente.docente_id
        )
        asesor_id = nuevo.usuario_id if reemplazado.es_asesor else expediente.asesor_id
        assert asesor_id is not None
        validar_jurado(verificados, presidente_id, asesor_id, justificacion)

    def aplicar(
        self, actor: Actor, expediente_id: UUID, cambio: CambioValidado, resultado: str,
        documento_id: UUID, decision_id: UUID,
    ) -> None:
        solicitud = cambio.solicitud
        estado = "RESUELTA_FAVORABLE" if resultado == "FAVORABLE" else "RESUELTA_DESFAVORABLE"
        anteriores: list[UUID] = []
        if cambio.nuevo is not None:
            expediente = _bloquear(self.repo, expediente_id)
            if solicitud.tipo == "ASESOR":
                if expediente.asesor_id is not None:
                    anteriores.append(expediente.asesor_id)
                self.repo.cambiar_asesor(expediente_id, cambio.nuevo)
            if cambio.miembro_reemplazado is not None:
                anteriores += [
                    m.docente_id for m in self.repo.miembros_vigentes(expediente_id)
                    if m.id == cambio.miembro_reemplazado
                ]
                self.repo.reemplazar_miembro(
                    cambio.miembro_reemplazado, cambio.nuevo, cambio.justificacion_contratados
                )
        self.repo.resolver_solicitud(
            solicitud.id, estado, documento_id, decision_id,
            cambio.nuevo.usuario_id if cambio.nuevo else None, self.ahora(),
        )
        expediente = _bloquear(self.repo, expediente_id)
        que = "de asesor" if solicitud.tipo == "ASESOR" else "de miembro del jurado"
        texto = "favorable" if resultado == "FAVORABLE" else "desfavorable"
        nuevos = [cambio.nuevo.usuario_id] if cambio.nuevo else []
        self.notificar(
            [solicitud.solicitante_id, *_participantes(expediente), *anteriores, *nuevos],
            "SOLICITUD_CAMBIO",
            f"Se registró el acto resolutivo ({texto}) de la solicitud de cambio {que} del "
            f"expediente {expediente.codigo}.",
            expediente_id, actor.usuario_id,
        )


def _uuid(valor: object) -> UUID:
    try:
        return UUID(str(valor))
    except ValueError:
        return UUID(int=0)


# --- Retiro de integrante (Art. 23; spec, casos límite) ---------------------------------------


class RegistrarRetiro:
    """Lo registra un integrante (ESTUDIANTE) o el Personal administrativo de la facultad. No
    modifica integrantes, subprocesos ni estados: queda para resolución de la Facultad."""

    def __init__(
        self, repo: RepositorioGestion, ahora: Callable[[], datetime], auditar: Auditar,
        notificar: Notificar,
    ) -> None:
        self.repo, self.ahora, self.auditar, self.notificar = repo, ahora, auditar, notificar

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, integrante_id: UUID, motivo: str,
        sustento_id: UUID | None, archivo: tuple[BinaryIO, str] | None = None,
    ) -> RetiroDatos:
        """El sustento es opcional: un documento del expediente (`sustento_id`) o un archivo
        nuevo (`archivo`, se guarda como documento SUSTENTO), no ambos."""
        motivo = _texto_obligatorio(motivo, "motivo", JUSTIFICACION_MINIMA)
        if archivo is not None and sustento_id is not None:
            raise ReglaNegocioViolada(
                "Adjunte un archivo o indique un documento del expediente, no ambos.",
                codigo="DATOS_INVALIDOS", campos={"archivo": ["Elija una sola opción."]},
            )
        with self.repo.transaccion():
            _exigir_ambito(
                self.repo, actor, expediente_id, {Rol.ESTUDIANTE, Rol.PERSONAL_ADMINISTRATIVO}
            )
            expediente = _bloquear(self.repo, expediente_id)
            if len(expediente.integrantes) < 2:
                raise ReglaNegocioViolada(
                    "El retiro de un integrante solo se registra en una tesis de dos integrantes.",
                    codigo="TESIS_INDIVIDUAL",
                )
            if expediente.estado == p.CONCLUIDO:
                raise TransicionNoPermitida("El expediente ya concluyó.")
            integrante = next((i for i in expediente.integrantes if i.id == integrante_id), None)
            if integrante is None:
                raise ReglaNegocioViolada(
                    "Elija un integrante del expediente.", codigo="DATOS_INVALIDOS",
                    campos={"integrante_id": ["Integrante no válido."]},
                )
            if any(
                r.integrante_id == integrante_id and r.estado == "PENDIENTE_RESOLUCION"
                for r in self.repo.retiros(expediente_id)
            ):
                raise Conflicto(
                    "Ya hay un retiro registrado de ese integrante pendiente de resolución.",
                    codigo="RETIRO_YA_REGISTRADO",
                )
            if sustento_id is not None:
                documento = self.repo.documento(sustento_id)
                if documento is None or documento.expediente_id != expediente_id:
                    raise ReglaNegocioViolada(
                        "El sustento debe ser un documento del expediente.",
                        codigo="DATOS_INVALIDOS", campos={"documento_id": ["No válido."]},
                    )
            if archivo is not None:
                sustento_id = self.repo.guardar_sustento(expediente_id, *archivo, actor)
            retiro_id = self.repo.crear_retiro(
                expediente_id, integrante_id, motivo, sustento_id, actor, self.ahora()
            )
            self.auditar(
                actor, "RETIRO_INTEGRANTE_REGISTRADO", expediente_id,
                {"retiro_id": str(retiro_id), "integrante_id": str(integrante_id)},
            )
            self.notificar(
                _destinatarios_retiro(self.repo, expediente), "RETIRO_INTEGRANTE",
                f"Se registró el retiro o cambio de situación de un integrante del expediente "
                f"{expediente.codigo}. Lo resuelve la Facultad (Art. 23); el sistema no cambia "
                "el trámite.",
                expediente_id, actor.usuario_id,
            )
            retiro = self.repo.retiro(retiro_id)
            assert retiro is not None
            return retiro


class RegistrarResolucionRetiro:
    """El Personal administrativo de la facultad adjunta la resolución de la Facultad. No aplica
    sus consecuencias: la continuidad y los cambios de integrantes no se automatizan."""

    def __init__(
        self, repo: RepositorioGestion, ahora: Callable[[], datetime], auditar: Auditar,
        notificar: Notificar,
    ) -> None:
        self.repo, self.ahora, self.auditar, self.notificar = repo, ahora, auditar, notificar

    def ejecutar(self, actor: Actor, retiro_id: UUID, documento_id: UUID) -> RetiroDatos:
        retiro = self.repo.retiro(retiro_id)
        if retiro is None:
            raise NoEncontrado("El retiro no existe.")
        with self.repo.transaccion():
            _exigir_ambito(self.repo, actor, retiro.expediente_id, {Rol.PERSONAL_ADMINISTRATIVO})
            expediente = _bloquear(self.repo, retiro.expediente_id)
            actual = self.repo.retiro(retiro_id)
            assert actual is not None
            if actual.estado != "PENDIENTE_RESOLUCION":
                raise Conflicto(
                    "La resolución de este retiro ya fue registrada.",
                    codigo="RETIRO_YA_RESUELTO",
                )
            _documento_emitido(self.repo, documento_id, expediente.id)
            self.repo.registrar_resolucion_retiro(retiro_id, documento_id, self.ahora())
            self.auditar(
                actor, "RESOLUCION_RETIRO_REGISTRADA", expediente.id,
                {"retiro_id": str(retiro_id), "documento_id": str(documento_id)},
            )
            self.notificar(
                _destinatarios_retiro(self.repo, expediente),
                "RETIRO_INTEGRANTE",
                f"Se registró la resolución de la Facultad sobre el retiro de un integrante del "
                f"expediente {expediente.codigo}. Su aplicación no es automática.",
                expediente.id, actor.usuario_id,
            )
            nuevo = self.repo.retiro(retiro_id)
            assert nuevo is not None
            return nuevo


def _destinatarios_retiro(repo: RepositorioGestion, expediente: ExpedienteGestion) -> list[UUID]:
    """Los integrantes (también el que se retira, si no es quien registra), el asesor y el
    Director de Escuela (data-model, RetiroIntegrante). Quien actúa se excluye al notificar."""
    otros = [i.usuario_id for i in expediente.integrantes]
    asesor = [expediente.asesor_id] if expediente.asesor_id else []
    directores = repo.responsables(
        Rol.DIRECTOR_ESCUELA.value, expediente.facultad_id, expediente.escuela_id
    )
    return [*otros, *asesor, *directores]


# --- Originalidad (FR-015; Art. 21, 30) -------------------------------------------------------


class AnalizarOriginalidad:
    """Envía el documento del proyecto o de la tesis al servicio de originalidad y guarda el
    porcentaje y la constancia. Si el servicio no responde, el documento queda NO_DISPONIBLE y
    se reintenta con la verificación genérica del núcleo."""

    def __init__(
        self, repo: RepositorioGestion, servicio: Originalidad, ahora: Callable[[], datetime]
    ) -> None:
        self.repo, self.servicio, self.ahora = repo, servicio, ahora

    def analizar(
        self, documento: DocumentoGestion, trabajo: str, registrado_por: UUID | None
    ) -> str:
        contenido, nombre = self.repo.contenido(documento.id)
        try:
            analisis = self.servicio.analizar(contenido, nombre, trabajo)
        except ServicioExternoNoDisponible:
            return "NO_DISPONIBLE"
        self.repo.guardar_originalidad(
            documento.expediente_id, trabajo,
            {
                "analisis_id": analisis.analisis_id,
                "porcentaje_similitud": analisis.porcentaje_similitud,
                "constancia_url": analisis.constancia_url,
                "documento_id": str(documento.id),
                "registrado_en": self.ahora().isoformat(),
                "registrado_por": str(registrado_por) if registrado_por else None,
            },
        )
        return "VERIFICADO"


class RegistrarOriginalidad:
    """Lo registra el asesor, que da fe de la originalidad (Art. 30), o el Personal
    administrativo de la facultad. El resultado no se califica ni condiciona el trámite."""

    def __init__(
        self, repo: RepositorioGestion, analizar: AnalizarOriginalidad, auditar: Auditar,
        notificar: Notificar,
    ) -> None:
        self.repo, self.analizar, self.auditar, self.notificar = repo, analizar, auditar, notificar

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, trabajo: str, documento_id: UUID
    ) -> DocumentoGestion:
        if trabajo not in DOCUMENTO_DEL_TRABAJO:
            raise ReglaNegocioViolada(
                "Indique si se analiza el proyecto de tesis o la tesis.",
                codigo="DATOS_INVALIDOS", campos={"trabajo": ["Valor no válido."]},
            )
        with self.repo.transaccion():
            _exigir_ambito(
                self.repo, actor, expediente_id, {Rol.ASESOR, Rol.PERSONAL_ADMINISTRATIVO}
            )
            expediente = _bloquear(self.repo, expediente_id)
            documento = self.repo.documento(documento_id)
            if (
                documento is None
                or documento.expediente_id != expediente_id
                or documento.tipo_requisito != DOCUMENTO_DEL_TRABAJO[trabajo]
                or not documento.vigente
            ):
                raise ReglaNegocioViolada(
                    "Elija el documento vigente " + NOMBRE_TRABAJO[trabajo] + " del expediente.",
                    codigo="DATOS_INVALIDOS", campos={"documento_id": ["Documento no válido."]},
                )
            resultado = self.analizar.analizar(documento, trabajo, actor.usuario_id)
            self.repo.marcar_verificacion(documento_id, resultado)
            self.auditar(
                actor, "ORIGINALIDAD_REGISTRADA", expediente_id,
                {"tipo": trabajo, "resultado": resultado, "documento_id": str(documento_id)},
            )
            if resultado == "VERIFICADO":
                self.notificar(
                    _participantes(expediente), "ORIGINALIDAD",
                    f"Se registró la verificación de originalidad {NOMBRE_TRABAJO[trabajo]} del "
                    f"expediente {expediente.codigo}.",
                    expediente_id, actor.usuario_id,
                )
            actualizado = self.repo.documento(documento_id)
            assert actualizado is not None
            return actualizado
