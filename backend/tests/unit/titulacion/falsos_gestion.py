"""Dobles en memoria del puerto `RepositorioGestion` para las pruebas unitarias de solicitudes
de cambio (T092) y retiros (T093). Registra cada llamada que modifica datos en `mutaciones`."""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from typing import Any, BinaryIO
from uuid import UUID, uuid4

from modulos.expedientes.aplicacion.puertos import Actor
from modulos.identidad.dominio.permisos import AmbitoExpediente, Asignacion, Rol
from modulos.integraciones.aplicacion.puertos import SituacionDocente
from modulos.titulacion.aplicacion.casos_uso import CuentaDocente, MiembroDatos
from modulos.titulacion.aplicacion.gestion import (
    DocumentoGestion,
    ExpedienteGestion,
    IntegranteGestion,
    RetiroDatos,
    SolicitudDatos,
)
from modulos.titulacion.proyecto.dominio.reglas import DocenteVerificado

AHORA = datetime.fromisoformat("2026-12-14T10:00:00-05:00")
FACULTAD, ESCUELA = 1, 10

TESISTA1, TESISTA2, ASESOR, JURADO1, JURADO2, NUEVO, CONTRATADO = (uuid4() for _ in range(7))
PERSONAL, DECANO, DIRECTOR = uuid4(), uuid4(), uuid4()
# dni → (condición, categoría, antigüedad)
SITUACIONES = {
    "1": ("NOMBRADO", "ASOCIADO", 10), "2": ("NOMBRADO", "PRINCIPAL", 20),
    "3": ("NOMBRADO", "AUXILIAR", 5), "4": ("NOMBRADO", "ASOCIADO", 8),
    "5": ("CONTRATADO", "AUXILIAR", 1),
}
DNI = {ASESOR: "1", JURADO1: "2", JURADO2: "3", NUEVO: "4", CONTRATADO: "5"}


class PersonalFalso:
    def situacion(self, dni: str) -> SituacionDocente | None:
        datos = SITUACIONES.get(dni)
        return SituacionDocente(dni, *datos, True) if datos else None


def actor(usuario: UUID, rol: Rol) -> Actor:
    ambito: dict[str, Any] = {}
    if rol in (Rol.DECANO, Rol.PERSONAL_ADMINISTRATIVO):
        ambito = {"facultad_id": FACULTAD}
    if rol is Rol.DIRECTOR_ESCUELA:
        ambito = {"escuela_id": ESCUELA}
    return Actor(usuario, Asignacion(uuid4(), usuario, rol, **ambito))


@dataclass
class RepoFalso:
    estado: str = "EN_PROYECTO"
    grupal: bool = True
    mutaciones: list[tuple[str, Any]] = field(default_factory=list)
    solicitudes_: dict[UUID, SolicitudDatos] = field(default_factory=dict)
    retiros_: dict[UUID, RetiroDatos] = field(default_factory=dict)
    documentos: dict[UUID, DocumentoGestion] = field(default_factory=dict)
    expediente_id: UUID = field(default_factory=uuid4)
    asesor: UUID = ASESOR

    def __post_init__(self) -> None:
        self.integrantes = (IntegranteGestion(uuid4(), TESISTA1, "Tesista Uno"),) + (
            (IntegranteGestion(uuid4(), TESISTA2, "Tesista Dos"),) if self.grupal else ()
        )
        self.miembros = [
            MiembroDatos(uuid4(), JURADO1, "Jurado Uno", "PRESIDENTE", False, {}),
            MiembroDatos(uuid4(), ASESOR, "Asesor", "MIEMBRO", True, {}),
            MiembroDatos(uuid4(), JURADO2, "Jurado Dos", "MIEMBRO", False, {}),
        ]

    # --- lectura -----------------------------------------------------------------------------

    @contextmanager
    def transaccion(self) -> Iterator[None]:
        yield

    def bloquear_expediente(self, expediente_id: UUID) -> ExpedienteGestion | None:
        if expediente_id != self.expediente_id:
            return None
        return ExpedienteGestion(
            self.expediente_id, "TIT-2026-000099", self.estado, FACULTAD, ESCUELA,
            self.integrantes, self.asesor, True,
        )

    def ambito(self, expediente_id: UUID) -> AmbitoExpediente | None:
        if expediente_id != self.expediente_id:
            return None
        return AmbitoExpediente(
            FACULTAD, ESCUELA, frozenset(i.usuario_id for i in self.integrantes),
            frozenset({self.asesor}), frozenset(m.docente_id for m in self.miembros),
        )

    def miembros_vigentes(self, expediente_id: UUID) -> list[MiembroDatos]:
        return list(self.miembros)

    def docente(self, usuario_id: UUID) -> CuentaDocente | None:
        return CuentaDocente(usuario_id, DNI[usuario_id], "Docente") if usuario_id in DNI else None

    def solicitudes(self, expediente_id: UUID) -> list[SolicitudDatos]:
        return [s for s in self.solicitudes_.values() if s.expediente_id == expediente_id]

    def solicitud(self, solicitud_id: UUID, *, bloquear: bool = False) -> SolicitudDatos | None:
        return self.solicitudes_.get(solicitud_id)

    def retiros(self, expediente_id: UUID) -> list[RetiroDatos]:
        return [r for r in self.retiros_.values() if r.expediente_id == expediente_id]

    def retiro(self, retiro_id: UUID) -> RetiroDatos | None:
        return self.retiros_.get(retiro_id)

    def documento(self, documento_id: UUID) -> DocumentoGestion | None:
        return self.documentos.get(documento_id)

    def contenido(self, documento_id: UUID) -> tuple[bytes, str]:
        return b"%PDF", "x.pdf"

    def responsables(self, rol: str, facultad_id: int, escuela_id: int) -> list[UUID]:
        return {Rol.DECANO.value: [DECANO], Rol.DIRECTOR_ESCUELA.value: [DIRECTOR]}.get(rol, [])

    # --- escritura ---------------------------------------------------------------------------

    def crear_solicitud(
        self, expediente_id: UUID, tipo: str, miembro_id: UUID | None, actor: Actor,
        justificacion: str, ahora: datetime,
    ) -> UUID:
        nuevo = uuid4()
        self.mutaciones.append(("crear_solicitud", tipo))
        self.solicitudes_[nuevo] = SolicitudDatos(
            nuevo, expediente_id, tipo, miembro_id, "", actor.usuario_id, "", actor.rol,
            justificacion, "PENDIENTE", ahora, None, "", None,
        )
        return nuevo

    def resolver_solicitud(
        self, solicitud_id: UUID, estado: str, documento_id: UUID, decision_id: UUID,
        reemplazo_id: UUID | None, ahora: datetime,
    ) -> None:
        self.mutaciones.append(("resolver_solicitud", (estado, decision_id, reemplazo_id)))
        self.solicitudes_[solicitud_id] = replace(
            self.solicitudes_[solicitud_id], estado=estado, resolucion_id=documento_id,
            resuelta_en=ahora,
        )

    def cambiar_asesor(self, expediente_id: UUID, nuevo: DocenteVerificado) -> None:
        self.mutaciones.append(("cambiar_asesor", nuevo.usuario_id))
        self.asesor = nuevo.usuario_id

    def reemplazar_miembro(
        self, miembro_id: UUID, nuevo: DocenteVerificado, justificacion_contratados: str
    ) -> None:
        self.mutaciones.append(("reemplazar_miembro", (miembro_id, nuevo.usuario_id)))
        self.miembros = [
            replace(m, id=uuid4(), docente_id=nuevo.usuario_id) if m.id == miembro_id else m
            for m in self.miembros
        ]

    def crear_retiro(
        self, expediente_id: UUID, integrante_id: UUID, motivo: str, sustento_id: UUID | None,
        actor: Actor, ahora: datetime,
    ) -> UUID:
        nuevo = uuid4()
        self.mutaciones.append(("crear_retiro", integrante_id))
        self.retiros_[nuevo] = RetiroDatos(
            nuevo, expediente_id, integrante_id, "", motivo, sustento_id, ahora, actor.rol,
            "PENDIENTE_RESOLUCION", None, "", None,
        )
        return nuevo

    def registrar_resolucion_retiro(
        self, retiro_id: UUID, documento_id: UUID, ahora: datetime
    ) -> None:
        self.mutaciones.append(("registrar_resolucion_retiro", documento_id))
        self.retiros_[retiro_id] = replace(
            self.retiros_[retiro_id], estado="RESOLUCION_REGISTRADA", resolucion_id=documento_id
        )

    def guardar_sustento(
        self, expediente_id: UUID, contenido: BinaryIO, nombre: str, actor: Actor
    ) -> UUID:
        nuevo = uuid4()
        self.mutaciones.append(("guardar_sustento", nombre))
        self.documentos[nuevo] = DocumentoGestion(
            nuevo, expediente_id, "SUSTENTO", "", None, "", True, ""
        )
        return nuevo

    def marcar_verificacion(self, documento_id: UUID, estado: str) -> None:
        self.mutaciones.append(("marcar_verificacion", estado))

    def guardar_originalidad(
        self, expediente_id: UUID, trabajo: str, resultado: Mapping[str, Any]
    ) -> None:
        self.mutaciones.append(("guardar_originalidad", trabajo))

    # --- ayudas de prueba --------------------------------------------------------------------

    def emitido(self, numero: str = "RES-1", clase: str = "RESOLUCION") -> UUID:
        nuevo = uuid4()
        self.documentos[nuevo] = DocumentoGestion(
            nuevo, self.expediente_id, clase, numero, date(2026, 12, 13) if numero else None,
            "", True, "",
        )
        return nuevo


@dataclass
class Registro:
    """Auditoría y notificaciones capturadas."""

    auditoria: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    notificaciones: list[tuple[list[UUID], str, UUID | None]] = field(default_factory=list)

    def auditar(
        self, a: Actor, accion: str, expediente_id: UUID, resumen: Mapping[str, Any]
    ) -> None:
        self.auditoria.append((accion, dict(resumen)))

    def notificar(
        self, destinatarios: Sequence[UUID], tipo: str, mensaje: str, expediente_id: UUID,
        actor_id: UUID | None,
    ) -> None:
        self.notificaciones.append(([d for d in destinatarios if d != actor_id], tipo, actor_id))

    def ahora(self) -> datetime:
        return AHORA
