"""Casos de uso comunes del núcleo de expedientes (T042; FR-002–FR-008; research R2, R4, R5,
R8, R19; data-model §3).

Reglas transversales:
- **Permisos**: el mapa general de `identidad` (acción y ámbito del rol activo) y, además, la
  máquina inscrita (qué rol ejecuta cada transición) y la regla de cada tipo de decisión. Un
  acceso denegado responde 403 y queda en la auditoría (fuera de la transacción revertida).
- **Concurrencia** (research R19): los casos de uso que cambian estado leen el expediente y
  después el subproceso "para modificar" (bloqueados) y validan sobre esa lectura. Todo ocurre
  en una transacción: si algo falla, no se guarda nada.
- **Etapas** (data-model §3, "Estados de la máquina y etapas"): el motor completa, crea o
  mantiene la etapa según la máquina; el plazo se cuenta desde el evento que declara la regla.
- **Efectos posteriores**: se invocan en la misma transacción que la transición.
- **Notificaciones**: se envían por el puerto `CanalNotificacion` después de confirmar la
  transacción, para no avisar de algo que se revirtió.
- **Auditoría**: cada acción registra el rol activo, sin IP ni texto libre (research R10).
- **Ningún proceso automático** usa estos casos de uso para cambiar estados: todos exigen un
  `Actor` con su rol activo.
"""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, BinaryIO
from uuid import UUID

from modulos.compartido.aplicacion.puertos import (
    AlmacenDocumentos,
    Auditor,
    CanalNotificacion,
    EventoAuditoria,
    NotificacionSaliente,
    Reloj,
)
from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    Conflicto,
    NoEncontrado,
    ReglaNegocioViolada,
    RequisitoFaltante,
    ServicioExternoNoDisponible,
    TransicionNoPermitida,
)
from modulos.expedientes.dominio.avisos_normativos import avisos_para
from modulos.expedientes.dominio.etapa import EstadoEtapa, esta_vencida
from modulos.expedientes.dominio.maquina_estados import (
    DefinicionEtapa,
    EventoInicioPlazo,
    MaquinaEstados,
    TipoTransicion,
    Transicion,
)
from modulos.identidad.dominio.permisos import (
    ROLES_INSTITUCIONALES,
    ROLES_POR_FACULTAD,
    Accion,
    AmbitoExpediente,
    Rol,
    puede,
)

from .puertos import (
    Actor,
    AmbitoConsulta,
    ContextoDecision,
    DirectorioUsuarios,
    DocumentoDatos,
    EtapaDatos,
    ExpedienteDatos,
    FilaBandeja,
    FiltroBandeja,
    GeneradorCodigoExpediente,
    IntegranteDatos,
    LectorHistorial,
    LectorParametros,
    NuevaEtapa,
    NuevoDocumento,
    ObservacionDatos,
    ProveedorCalendario,
    RecepcionDatos,
    RegistroVisible,
    RepositorioExpedientes,
    ResponsablesRol,
    SubprocesoDatos,
    UnidadTrabajo,
    Vocabulario,
)
from .registro import RegistroProcedimientos

registro_log = logging.getLogger(__name__)

ENTIDAD = "Expediente"
CLASES_EMITIDAS = frozenset({"DICTAMEN", "ACTO_ADMINISTRATIVO", "RESOLUCION", "ACTA"})
RESULTADOS = frozenset({"FAVORABLE", "DESFAVORABLE"})
ROLES_DESIGNADOS = frozenset({Rol.ASESOR.value, Rol.JURADO.value})
ACCION_POR_TIPO = {
    TipoTransicion.ORDINARIA: Accion.TRANSITAR_ETAPA,
    TipoTransicion.SUBSANACION: Accion.SUBSANAR_OBSERVACION,
    TipoTransicion.ENVIO: Accion.ENVIAR_EXPEDIENTE,
    TipoTransicion.RECEPCION: Accion.REGISTRAR_RECEPCION_FISICA,
    TipoTransicion.OBSERVACION: Accion.REGISTRAR_OBSERVACION,
}

# Historial visible (research R4): solo estos eventos, sin resumen técnico, accesos denegados
# ni descargas.
EVENTOS_VISIBLES = {
    "EXPEDIENTE_CREADO": "Expediente creado",
    "EXPEDIENTE_ENVIADO": "Solicitud enviada",
    "RECEPCION_REGISTRADA": "Recepción física registrada en Mesa de Partes",
    "TRANSICION": "Cambio de estado",
    "OBSERVACION_REGISTRADA": "Observaciones registradas",
    "OBSERVACION_LEVANTADA": "Observación levantada",
    "DECISION_REGISTRADA": "Decisión de la autoridad registrada",
    "DOCUMENTO_ADJUNTADO": "Documento adjuntado",
    "SUBPROCESO_ABIERTO": "Fase abierta",
    "SUBPROCESO_CONCLUIDO": "Fase concluida",
    "ESTADO_GENERAL_CAMBIADO": "Cambio de fase del expediente",
    # Registros propios de los procedimientos (titulación: FR-015, FR-022; Art. 23).
    "SOLICITUD_CAMBIO_REGISTRADA": "Solicitud de cambio registrada",
    "RETIRO_INTEGRANTE_REGISTRADO": "Retiro de integrante registrado",
    "RESOLUCION_RETIRO_REGISTRADA": "Resolución de la Facultad sobre el retiro registrada",
    "ORIGINALIDAD_REGISTRADA": "Verificación de originalidad registrada",
}


@dataclass
class Dependencias:
    repositorio: RepositorioExpedientes
    registro: RegistroProcedimientos
    unidad_trabajo: UnidadTrabajo
    auditor: Auditor
    reloj: Reloj
    canal: CanalNotificacion
    calendario: ProveedorCalendario
    almacen: AlmacenDocumentos
    parametros: LectorParametros
    generador: GeneradorCodigoExpediente
    historial: LectorHistorial
    directorio: DirectorioUsuarios
    responsables: ResponsablesRol | None = None


@dataclass(frozen=True)
class Objetivo:
    """Sobre qué máquina actúa una acción: la del expediente o la de un subproceso."""

    clave: str
    maquina: MaquinaEstados
    estado: str
    etapa_id: UUID | None
    subproceso: SubprocesoDatos | None


@dataclass(frozen=True)
class AccionDisponible:
    accion: str
    etiqueta: str
    subproceso_id: UUID | None
    tipo_decision: str | None = None
    tipo: str = "ORDINARIA"  # TipoTransicion: indica a la interfaz qué ruta usa la acción


@dataclass(frozen=True)
class RequisitoEstado:
    codigo: str
    descripcion: str
    articulo: str
    obligatorio: bool
    cumplido: bool
    documento: DocumentoDatos | None
    subproceso_id: UUID | None
    tipo_dato: str = ""
    validacion_pendiente: str = ""


@dataclass(frozen=True)
class DetalleExpediente:
    expediente: ExpedienteDatos
    etapa_actual: EtapaDatos | None
    numero_expediente_oficial: str | None
    subprocesos: list[SubprocesoDatos]
    etapas: list[EtapaDatos]
    requisitos: list[RequisitoEstado]
    observaciones_pendientes: list[ObservacionDatos]
    acciones_disponibles: list[AccionDisponible]
    recepciones: list[RecepcionDatos]
    documentos: list[DocumentoDatos]
    avisos_normativos: list[str]
    ahora: datetime


@dataclass(frozen=True)
class EventoHistorial:
    fecha_hora: datetime
    evento: str
    descripcion: str
    rol_activo: str
    actor: str | None
    etapa: str | None
    subproceso_id: str | None
    documento_id: str | None


@dataclass(frozen=True)
class ArchivoNuevo:
    contenido: BinaryIO
    nombre: str


@dataclass
class _Cambio:
    antes: str
    despues: str
    etapa: str | None
    resumen: dict[str, Any] = field(default_factory=dict)


class CasoExpediente:
    """Base de los casos de uso: transacción, permisos, selección del subproceso y motor."""

    def __init__(self, dependencias: Dependencias) -> None:
        self.d = dependencias
        self._avisos: list[NotificacionSaliente] = []

    # --- Transacción, auditoría y notificaciones -----------------------------------------------

    def _en_transaccion[R](
        self, actor: Actor, accion: str, expediente_id: UUID | None, operacion: Callable[[], R]
    ) -> R:
        self._avisos = []
        self._actor_id: UUID | None = actor.usuario_id
        try:
            with self.d.unidad_trabajo.transaccion():
                resultado = operacion()
        except AccesoDenegado:
            # El registro del acceso denegado se guarda fuera de la transacción revertida.
            self._auditar(
                actor, "ACCESO_DENEGADO", expediente_id, {"accion_solicitada": accion}
            )
            self._avisos = []
            raise
        except Exception:
            self._avisos = []
            raise
        for aviso in self._avisos:
            try:
                self.d.canal.enviar(aviso)
            except Exception:  # noqa: BLE001 - la acción ya se confirmó; no se revierte
                registro_log.exception("No se pudo enviar la notificación %s", aviso.tipo)
        self._avisos = []
        return resultado

    def _auditar(
        self, actor: Actor, accion: str, expediente_id: UUID | None, resumen: Mapping[str, Any],
        *, entidad: str = ENTIDAD, entidad_id: UUID | None = None,
    ) -> None:
        self.d.auditor.registrar(
            EventoAuditoria(
                accion=accion,
                entidad=entidad,
                entidad_id=str(entidad_id or expediente_id or ""),
                rol_activo=actor.rol,
                usuario_id=actor.usuario_id,
                expediente_id=expediente_id,
                resumen=dict(resumen),
            )
        )

    def _notificar(
        self, destinatarios: Sequence[UUID], tipo: str, mensaje: str, expediente: ExpedienteDatos,
        etapa_id: UUID | None = None,
    ) -> None:
        self.d.registro.validar_vocabulario(
            expediente.procedimiento, Vocabulario.NOTIFICACION, tipo
        )
        for destinatario in dict.fromkeys(destinatarios):
            if destinatario == getattr(self, "_actor_id", None):
                continue  # quien actúa no se notifica a sí mismo
            self._avisos.append(
                NotificacionSaliente(destinatario, tipo, mensaje, expediente.id, etapa_id)
            )

    @staticmethod
    def _estudiantes(
        expediente: ExpedienteDatos, subproceso: SubprocesoDatos | None
    ) -> list[UUID]:
        if subproceso is not None and subproceso.integrante_usuario_id is not None:
            return [subproceso.integrante_usuario_id]
        return [i.usuario_id for i in expediente.integrantes]

    # --- Lectura y permisos --------------------------------------------------------------------

    def _obtener(self, expediente_id: UUID, *, bloquear: bool = False) -> ExpedienteDatos:
        repo = self.d.repositorio
        expediente = (
            repo.obtener_para_modificar(expediente_id) if bloquear else repo.obtener(expediente_id)
        )
        if expediente is None:
            raise NoEncontrado("El expediente no existe.")
        return expediente

    def _ambito(self, expediente: ExpedienteDatos) -> AmbitoExpediente:
        participantes = self.d.registro.participantes(expediente.procedimiento)
        return AmbitoExpediente(
            facultad_id=expediente.facultad_id,
            escuela_id=expediente.escuela_id,
            integrantes=frozenset(i.usuario_id for i in expediente.integrantes),
            asesores=participantes.participantes(expediente.id, Rol.ASESOR.value),
            jurados=participantes.participantes(expediente.id, Rol.JURADO.value),
        )

    def _puede(self, actor: Actor, accion: Accion, expediente: ExpedienteDatos) -> bool:
        return puede(actor.asignacion, accion, self._ambito(expediente))

    def _exigir(self, actor: Actor, accion: Accion, expediente: ExpedienteDatos) -> None:
        if not self._puede(actor, accion, expediente):
            raise AccesoDenegado("No tiene permiso para esta acción sobre este expediente.")

    def _seleccionar(
        self, expediente: ExpedienteDatos, subproceso_id: UUID | None, actor: Actor,
        *, bloquear: bool = False,
    ) -> SubprocesoDatos | None:
        """Regla genérica de selección del subproceso (data-model §3)."""
        subprocesos = self.d.repositorio.subprocesos(expediente.id)
        if subproceso_id is not None:
            elegido = next((s for s in subprocesos if s.id == subproceso_id), None)
            if elegido is None:
                raise AccesoDenegado("El subproceso indicado no pertenece al expediente.")
        elif not subprocesos:
            return None
        else:
            abiertos = [s for s in subprocesos if s.abierto]
            if len(abiertos) > 1:
                raise ReglaNegocioViolada(
                    "El expediente tiene más de un subproceso abierto: indique subproceso_id.",
                    codigo="SUBPROCESO_REQUERIDO",
                    campos={"subproceso_id": ["Es obligatorio en este expediente."]},
                )
            if not abiertos:
                raise TransicionNoPermitida("El expediente no tiene un subproceso abierto.")
            elegido = abiertos[0]
        if (
            actor.rol == Rol.ESTUDIANTE.value
            and elegido.integrante_usuario_id not in (None, actor.usuario_id)
        ):
            raise AccesoDenegado("El subproceso indicado corresponde a otro integrante.")
        if bloquear:
            return self.d.repositorio.subproceso_para_modificar(elegido.id)
        return elegido

    def _objetivo(
        self, expediente: ExpedienteDatos, subproceso: SubprocesoDatos | None
    ) -> Objetivo:
        clave, maquina = self.d.registro.maquina(
            expediente.procedimiento, subproceso.tipo if subproceso else None
        )
        if subproceso is not None:
            return Objetivo(clave, maquina, subproceso.estado, subproceso.etapa_actual_id,
                            subproceso)
        return Objetivo(clave, maquina, expediente.estado, expediente.etapa_actual_id, None)

    # --- Motor: transiciones, etapas y plazos --------------------------------------------------

    def _vence(
        self, expediente: ExpedienteDatos, parametro: str | None, desde: datetime
    ) -> datetime | None:
        plazos = expediente.parametros_congelados.get("plazos", {})
        valor = plazos.get(parametro) if parametro else None
        if not valor:
            return None
        vencimiento = self.d.calendario.calendario().vencimiento(
            desde, int(valor["cantidad"]), str(valor["unidad"])
        )
        return vencimiento.fecha_hora

    def _plazo(
        self, expediente: ExpedienteDatos, subproceso: SubprocesoDatos | None,
        definicion: DefinicionEtapa, ahora: datetime,
    ) -> tuple[datetime | None, datetime | None]:
        regla = definicion.plazo
        if regla is None:
            return ahora, None
        if regla.evento_inicio is EventoInicioPlazo.SIN_EVENTO:
            return None, None
        if regla.evento_inicio is EventoInicioPlazo.TRANSICION:
            inicio: datetime | None = ahora
        else:
            recepcion = self.d.repositorio.ultima_recepcion(
                expediente.id, subproceso.id if subproceso else None
            )
            inicio = recepcion.fecha_oficial if recepcion else None
        if inicio is None:
            return None, None
        return inicio, self._vence(expediente, regla.parametro, inicio)

    def _crear_etapa(
        self, expediente: ExpedienteDatos, subproceso: SubprocesoDatos | None,
        definicion: DefinicionEtapa, estado: EstadoEtapa, ahora: datetime,
    ) -> UUID:
        inicio, vence = self._plazo(expediente, subproceso, definicion, ahora)
        designados: frozenset[UUID] = frozenset()
        if definicion.rol_responsable in ROLES_DESIGNADOS:
            designados = self.d.registro.participantes(expediente.procedimiento).participantes(
                expediente.id, definicion.rol_responsable
            )
        responsable = next(iter(designados)) if len(designados) == 1 else None
        etapa_id = self.d.repositorio.crear_etapa(
            NuevaEtapa(
                expediente_id=expediente.id,
                subproceso_id=subproceso.id if subproceso else None,
                codigo=definicion.codigo,
                nombre=definicion.nombre,
                rol_responsable=definicion.rol_responsable,
                responsable_id=responsable,
                estado=estado.value,
                inicio=inicio,
                vence=vence,
            )
        )
        # FR-024: al llegar a una etapa se notifica a sus responsables (la persona designada o,
        # si la etapa es de un rol, a quienes lo tienen en el ámbito del expediente) y a los
        # estudiantes.
        estudiantes = self._estudiantes(expediente, subproceso)
        responsables = list(designados)
        if (
            not responsables and self.d.responsables is not None
            and definicion.rol_responsable not in ROLES_DESIGNADOS
            and definicion.rol_responsable != Rol.ESTUDIANTE.value
        ):
            responsables = list(self.d.responsables.usuarios(
                definicion.rol_responsable, expediente.facultad_id, expediente.escuela_id
            ))
        if responsables:
            self._notificar(
                sorted(responsables, key=str), "ETAPA_ASIGNADA",
                f"Se le asignó la etapa {definicion.nombre} del expediente {expediente.codigo}.",
                expediente, etapa_id,
            )
        if self.d.responsables is not None:
            pendientes = [u for u in estudiantes if u not in set(responsables)]
            texto = (
                f"Su expediente {expediente.codigo} requiere su acción: {definicion.nombre}."
                if definicion.rol_responsable == Rol.ESTUDIANTE.value
                else f"Su expediente {expediente.codigo} pasó a la etapa {definicion.nombre}."
            )
            self._notificar(pendientes, "ETAPA_ASIGNADA", texto, expediente, etapa_id)
        return etapa_id

    def _sincronizar_expediente(self, expediente_id: UUID) -> None:
        """Con subprocesos: etapa y tipo del único subproceso abierto (data-model §3)."""
        abiertos = [s for s in self.d.repositorio.subprocesos(expediente_id) if s.abierto]
        campos: dict[str, Any] = {"etapa_actual_id": None}
        if len(abiertos) == 1:
            campos["etapa_actual_id"] = abiertos[0].etapa_actual_id
        if abiertos:
            campos["subproceso_actual"] = abiertos[-1].tipo
        self.d.repositorio.guardar_expediente(expediente_id, **campos)

    def _aplicar(
        self, actor: Actor, expediente: ExpedienteDatos, objetivo: Objetivo,
        transicion: Transicion,
    ) -> _Cambio:
        """Aplica una transición ya validada: etapas, estado, cierre y efecto posterior."""
        repo, ahora = self.d.repositorio, self.d.reloj.ahora()
        maquina, subproceso = objetivo.maquina, objetivo.subproceso
        cambio = maquina.planificar(transicion)
        etapa_id = objetivo.etapa_id
        if cambio.completar_actual and etapa_id is not None:
            repo.actualizar_etapa(
                etapa_id, estado=EstadoEtapa.COMPLETADA.value, completada_en=ahora
            )
        if cambio.final:
            etapa_id = None
        elif cambio.nueva is not None and cambio.estado_etapa is not None:
            etapa_id = self._crear_etapa(
                expediente, subproceso, cambio.nueva, cambio.estado_etapa, ahora
            )
        elif etapa_id is not None and cambio.estado_etapa is not None:
            campos: dict[str, Any] = {"estado": cambio.estado_etapa.value}
            definicion = maquina.etapa_de(transicion.destino)
            if cambio.recalcular_plazo and definicion is not None:
                campos["inicio"], campos["vence"] = self._plazo(
                    expediente, subproceso, definicion, ahora
                )
            repo.actualizar_etapa(etapa_id, **campos)

        if subproceso is not None:
            repo.guardar_subproceso(
                subproceso.id, estado=transicion.destino, etapa_actual_id=etapa_id,
                **({"concluido_en": ahora} if cambio.final else {}),
            )
            self._sincronizar_expediente(expediente.id)
        else:
            repo.guardar_expediente(
                expediente.id, estado=transicion.destino, etapa_actual_id=etapa_id,
                **({"cerrado_en": ahora} if cambio.final else {}),
            )
        etapa = maquina.etapa_de(transicion.origen)
        resultado = _Cambio(
            transicion.origen, transicion.destino, etapa.codigo if etapa else None,
            {
                "accion": transicion.accion,
                "estado": {"antes": transicion.origen, "despues": transicion.destino},
                "etapa": etapa.codigo if etapa else None,
                "subproceso_id": str(subproceso.id) if subproceso else None,
            },
        )
        efecto = self.d.registro.definicion(expediente.procedimiento).efecto(
            objetivo.clave, transicion.accion
        )
        if efecto is not None:
            efecto.aplicar(ContextoEfectoNucleo(self, actor, expediente, subproceso, transicion))
        return resultado

    # --- Subprocesos (usados por efectos y procedimientos) -------------------------------------

    def _abrir_subproceso(
        self, actor: Actor, expediente: ExpedienteDatos, tipo: str, integrante_id: UUID | None
    ) -> UUID:
        """Idempotente: si el subproceso ya existe, devuelve el existente."""
        _, maquina = self.d.registro.maquina(expediente.procedimiento, tipo)
        existentes = self.d.repositorio.subprocesos(expediente.id)
        for s in existentes:
            if s.tipo == tipo and s.integrante_id == integrante_id:
                return s.id
        if integrante_id is not None and integrante_id not in {
            i.id for i in expediente.integrantes
        }:
            raise ReglaNegocioViolada(
                "El integrante no pertenece al expediente.", codigo="DATOS_INVALIDOS"
            )
        ahora = self.d.reloj.ahora()
        subproceso_id = self.d.repositorio.crear_subproceso(
            expediente_id=expediente.id, tipo=tipo, integrante_id=integrante_id,
            estado=maquina.estado_inicial, iniciado_en=ahora,
        )
        subproceso = next(
            s for s in self.d.repositorio.subprocesos(expediente.id) if s.id == subproceso_id
        )
        definicion, estado = maquina.etapa_inicial()
        etapa_id = self._crear_etapa(expediente, subproceso, definicion, estado, ahora)
        self.d.repositorio.guardar_subproceso(subproceso_id, etapa_actual_id=etapa_id)
        self._sincronizar_expediente(expediente.id)
        self._auditar(
            actor, "SUBPROCESO_ABIERTO", expediente.id,
            {"tipo": tipo, "subproceso_id": str(subproceso_id), "estado": maquina.estado_inicial},
            entidad="Subproceso", entidad_id=subproceso_id,
        )
        return subproceso_id

    def _concluir_subproceso(
        self, actor: Actor, expediente: ExpedienteDatos, subproceso_id: UUID
    ) -> None:
        """Idempotente. La etapa que deja de aplicar sin completarse pasa a ANULADA."""
        subproceso = self.d.repositorio.subproceso_para_modificar(subproceso_id)
        if subproceso.expediente_id != expediente.id:
            raise ReglaNegocioViolada(
                "El subproceso no pertenece al expediente.", codigo="DATOS_INVALIDOS"
            )
        if not subproceso.abierto:
            return
        ahora = self.d.reloj.ahora()
        if subproceso.etapa_actual_id is not None:
            etapa = self.d.repositorio.etapa(subproceso.etapa_actual_id)
            if etapa is not None and etapa.estado not in (
                EstadoEtapa.COMPLETADA.value, EstadoEtapa.ANULADA.value
            ):
                self.d.repositorio.actualizar_etapa(etapa.id, estado=EstadoEtapa.ANULADA.value)
        self.d.repositorio.guardar_subproceso(
            subproceso_id, etapa_actual_id=None, concluido_en=ahora
        )
        self._sincronizar_expediente(expediente.id)
        self._auditar(
            actor, "SUBPROCESO_CONCLUIDO", expediente.id,
            {"tipo": subproceso.tipo, "subproceso_id": str(subproceso_id)},
            entidad="Subproceso", entidad_id=subproceso_id,
        )

    def _cambiar_estado_general(
        self, actor: Actor, expediente_id: UUID, procedimiento: str, estado: str
    ) -> None:
        """Idempotente. Solo en procedimientos con subprocesos (estado general)."""
        definicion = self.d.registro.definicion(procedimiento)
        if estado not in definicion.estados_generales:
            raise ReglaNegocioViolada(
                f"El estado general {estado} no está inscrito.", codigo="ESTADO_NO_REGISTRADO"
            )
        actual = self._obtener(expediente_id)
        if actual.estado == estado:
            return
        campos: dict[str, Any] = {"estado": estado}
        if estado in definicion.estados_generales_finales:
            campos["cerrado_en"] = self.d.reloj.ahora()
        self.d.repositorio.guardar_expediente(expediente_id, **campos)
        self._auditar(
            actor, "ESTADO_GENERAL_CAMBIADO", expediente_id,
            {"estado": {"antes": actual.estado, "despues": estado}},
        )


class ContextoEfectoNucleo:
    """Implementa `ContextoEfecto`: lo que un efecto posterior puede hacer, en la misma
    transacción y con el mismo actor."""

    def __init__(
        self, caso: CasoExpediente, actor: Actor, expediente: ExpedienteDatos,
        subproceso: SubprocesoDatos | None, transicion: Transicion,
    ) -> None:
        self._caso, self._actor, self._expediente = caso, actor, expediente
        self.expediente_id = expediente.id
        self.subproceso_id = subproceso.id if subproceso else None
        self.transicion = transicion

    def integrantes(self) -> list[IntegranteDatos]:
        return list(self._expediente.integrantes)

    def subprocesos(self) -> list[SubprocesoDatos]:
        return self._caso.d.repositorio.subprocesos(self.expediente_id)

    def abrir_subproceso(self, tipo: str, integrante_id: UUID | None = None) -> UUID:
        return self._caso._abrir_subproceso(self._actor, self._expediente, tipo, integrante_id)

    def concluir_subproceso(self, subproceso_id: UUID) -> None:
        self._caso._concluir_subproceso(self._actor, self._expediente, subproceso_id)

    def cambiar_estado_general(self, estado: str) -> None:
        self._caso._cambiar_estado_general(
            self._actor, self.expediente_id, self._expediente.procedimiento, estado
        )


# --- Creación, parámetros y subprocesos ----------------------------------------------------------


class CongelarParametros(CasoExpediente):
    """Copia los requisitos y plazos vigentes al crear el expediente (research R5)."""

    def ejecutar(self, procedimiento: str, escuela_id: int) -> dict[str, Any]:
        definicion = self.d.registro.definicion(procedimiento)
        plazos = {}
        for codigo in sorted(definicion.parametros_de_plazo()):
            fila = self.d.parametros.plazo(codigo, escuela_id)
            if fila is not None:
                plazos[codigo] = {"cantidad": int(fila["cantidad"]), "unidad": str(fila["unidad"])}
        requisitos = [
            {
                "id": r["id"], "codigo": r["codigo"], "descripcion": r["descripcion"],
                "articulo": r["articulo"], "obligatorio": bool(r["obligatorio"]),
                "subproceso": r.get("subproceso") or "", "tipo_dato": r["tipo_dato"],
            }
            for r in self.d.parametros.requisitos(procedimiento, escuela_id)
        ]
        return {
            "requisitos": requisitos,
            "plazos": plazos,
            "congelado_en": self.d.reloj.ahora().isoformat(),
        }


class CrearExpediente(CasoExpediente):
    """Creación genérica: código del generador, parámetros congelados y estado inicial de la
    máquina inscrita, en una transacción. Cada procedimiento valida antes sus propias reglas
    (p. ej. la tesis grupal, FR-011)."""

    def ejecutar(
        self, actor: Actor, procedimiento: str, escuela_id: int, estudiantes: Sequence[UUID]
    ) -> ExpedienteDatos:
        if not puede(actor.asignacion, Accion.CREAR_EXPEDIENTE):
            self._auditar(actor, "ACCESO_DENEGADO", None, {"accion_solicitada": "CREAR"})
            raise AccesoDenegado("El rol activo no puede crear expedientes.")
        if not 1 <= len(estudiantes) <= 2 or len(set(estudiantes)) != len(estudiantes):
            raise ReglaNegocioViolada(
                "Un expediente tiene uno o dos integrantes distintos.", codigo="DATOS_INVALIDOS"
            )

        def operar() -> ExpedienteDatos:
            definicion = self.d.registro.definicion(procedimiento)
            congelados = CongelarParametros(self.d).ejecutar(procedimiento, escuela_id)
            estado = (
                definicion.maquina.estado_inicial if definicion.maquina is not None
                else definicion.estado_general_inicial
            )
            ahora = self.d.reloj.ahora()
            expediente_id = self.d.repositorio.crear_expediente(
                codigo=self.d.generador.generar(procedimiento), procedimiento=procedimiento,
                escuela_id=escuela_id, estado=estado, parametros_congelados=congelados,
                estudiantes=estudiantes, creado_en=ahora,
            )
            expediente = self._obtener(expediente_id, bloquear=True)
            if definicion.maquina is not None:
                etapa, estado_etapa = definicion.maquina.etapa_inicial()
                etapa_id = self._crear_etapa(expediente, None, etapa, estado_etapa, ahora)
                self.d.repositorio.guardar_expediente(expediente_id, etapa_actual_id=etapa_id)
            self._auditar(
                actor, "EXPEDIENTE_CREADO", expediente_id,
                {"procedimiento": procedimiento, "codigo": expediente.codigo, "estado": estado},
            )
            return self._obtener(expediente_id)

        return self._en_transaccion(actor, "CREAR_EXPEDIENTE", None, operar)


class AbrirSubproceso(CasoExpediente):
    """Abre un subproceso del tipo inscrito (idempotente). Lo usan los casos de uso de cada
    procedimiento, que autorizan antes su propia acción; aquí se exige el ámbito."""

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, tipo: str, integrante_id: UUID | None = None
    ) -> UUID:
        def operar() -> UUID:
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, Accion.CONSULTAR_EXPEDIENTE, expediente)
            return self._abrir_subproceso(actor, expediente, tipo, integrante_id)

        return self._en_transaccion(actor, "ABRIR_SUBPROCESO", expediente_id, operar)


class ConcluirSubproceso(CasoExpediente):
    def ejecutar(self, actor: Actor, expediente_id: UUID, subproceso_id: UUID) -> None:
        def operar() -> None:
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, Accion.CONSULTAR_EXPEDIENTE, expediente)
            self._concluir_subproceso(actor, expediente, subproceso_id)

        self._en_transaccion(actor, "CONCLUIR_SUBPROCESO", expediente_id, operar)


# --- Acciones que cambian estado -----------------------------------------------------------------


class EnviarExpediente(CasoExpediente):
    """El estudiante envía con los requisitos obligatorios completos (FR-005, FR-006)."""

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, subproceso_id: UUID | None = None
    ) -> None:
        def operar() -> None:
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, Accion.ENVIAR_EXPEDIENTE, expediente)
            subproceso = self._seleccionar(expediente, subproceso_id, actor, bloquear=True)
            objetivo = self._objetivo(expediente, subproceso)
            transicion = objetivo.maquina.transicion_de_tipo(objetivo.estado, TipoTransicion.ENVIO)
            objetivo.maquina.autorizar(transicion, actor.rol)
            faltantes = self._requisitos_faltantes(expediente, subproceso)
            if faltantes:
                raise RequisitoFaltante(
                    "Faltan requisitos obligatorios.", codigo="REQUISITO_FALTANTE",
                    campos={c: ["Requisito obligatorio sin presentar."] for c in faltantes},
                )
            cambio = self._aplicar(actor, expediente, objetivo, transicion)
            self._auditar(actor, "EXPEDIENTE_ENVIADO", expediente.id, cambio.resumen)

        self._en_transaccion(actor, "ENVIAR_EXPEDIENTE", expediente_id, operar)

    def _requisitos_faltantes(
        self, expediente: ExpedienteDatos, subproceso: SubprocesoDatos | None
    ) -> list[str]:
        tipo = subproceso.tipo if subproceso else ""
        vigentes = {
            d.tipo_requisito_id
            for d in self.d.repositorio.documentos(expediente.id)
            if d.clase == "REQUISITO" and d.vigente
            and d.subproceso_id == (subproceso.id if subproceso else None)
        }
        return [
            r["codigo"]
            for r in expediente.parametros_congelados.get("requisitos", [])
            if r["obligatorio"] and (r.get("subproceso") or "") == tipo
            and r["id"] not in vigentes
        ]


class EjecutarTransicion(CasoExpediente):
    """Derivar, elevar, remitir o subsanar (las 🔒 van por `RegistrarDecision`)."""

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, accion: str, subproceso_id: UUID | None = None
    ) -> None:
        def operar() -> None:
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, Accion.CONSULTAR_EXPEDIENTE, expediente)
            subproceso = self._seleccionar(expediente, subproceso_id, actor, bloquear=True)
            objetivo = self._objetivo(expediente, subproceso)
            candidata = objetivo.maquina.transicion(objetivo.estado, accion)
            general = ACCION_POR_TIPO.get(candidata.tipo)
            if general is not None and candidata.tipo in (
                TipoTransicion.ORDINARIA, TipoTransicion.SUBSANACION
            ):
                self._exigir(actor, general, expediente)
            pendientes = (
                self.d.repositorio.pendientes_en_etapa(objetivo.etapa_id)
                if objetivo.etapa_id else 0
            )
            transicion = objetivo.maquina.ejecutar(
                objetivo.estado, accion, actor.rol, observaciones_pendientes=pendientes
            )
            cambio = self._aplicar(actor, expediente, objetivo, transicion)
            self._auditar(actor, "TRANSICION", expediente.id, cambio.resumen)

        self._en_transaccion(actor, accion, expediente_id, operar)


class AplicarTransicionDelProcedimiento(CasoExpediente):
    """Transición interna de un procedimiento: la que la máquina declara **sin roles** (nunca se
    ofrece como acción genérica) y que solo ejecuta un caso de uso del procedimiento después de
    validar sus propias reglas (p. ej. el resultado de la calificación de la sustentación). Exige
    el ámbito del actor sobre el expediente; no admite transiciones 🔒 ni de envío o recepción."""

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, accion: str, subproceso_id: UUID | None = None,
        resumen: Mapping[str, Any] | None = None,
    ) -> None:
        def operar() -> None:
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, Accion.CONSULTAR_EXPEDIENTE, expediente)
            subproceso = self._seleccionar(expediente, subproceso_id, actor, bloquear=True)
            objetivo = self._objetivo(expediente, subproceso)
            transicion = objetivo.maquina.transicion(objetivo.estado, accion)
            if transicion.roles or transicion.tipo is not TipoTransicion.ORDINARIA:
                raise TransicionNoPermitida(f"La acción {accion} no es interna del procedimiento.")
            cambio = self._aplicar(actor, expediente, objetivo, transicion)
            self._auditar(actor, "TRANSICION", expediente.id, {**cambio.resumen, **(resumen or {})})

        self._en_transaccion(actor, accion, expediente_id, operar)


class RegistrarObservacion(CasoExpediente):
    """Observaciones en la etapa actual, con el máximo de rondas de la máquina (FR-014)."""

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, textos: Sequence[str],
        subproceso_id: UUID | None = None,
    ) -> list[ObservacionDatos]:
        textos = [t.strip() for t in textos]
        if not textos or not all(textos):
            raise ReglaNegocioViolada(
                "Indique al menos una observación con texto.", codigo="DATOS_INVALIDOS",
                campos={"observaciones": ["Cada observación debe tener texto."]},
            )

        def operar() -> list[ObservacionDatos]:
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, Accion.REGISTRAR_OBSERVACION, expediente)
            subproceso = self._seleccionar(expediente, subproceso_id, actor, bloquear=True)
            objetivo = self._objetivo(expediente, subproceso)
            transicion = objetivo.maquina.transicion_de_tipo(
                objetivo.estado, TipoTransicion.OBSERVACION
            )
            objetivo.maquina.autorizar(transicion, actor.rol)
            if objetivo.etapa_id is None:
                raise TransicionNoPermitida("El estado actual no tiene una etapa en curso.")
            etapa_id = objetivo.etapa_id
            ronda = objetivo.maquina.validar_ronda(self.d.repositorio.rondas(etapa_id))
            ahora = self.d.reloj.ahora()
            plazo = self._vence(expediente, transicion.parametro_plazo, ahora)
            ids = self.d.repositorio.crear_observaciones(
                etapa_id=etapa_id, ronda=ronda, autor_id=actor.usuario_id, textos=textos,
                plazo_levantamiento=plazo, creada_en=ahora,
            )
            cambio = self._aplicar(actor, expediente, objetivo, transicion)
            self._auditar(
                actor, "OBSERVACION_REGISTRADA", expediente.id,
                {**cambio.resumen, "ronda": ronda, "cantidad": len(ids)},
            )
            self._notificar(
                self._estudiantes(expediente, subproceso), "OBSERVACION",
                f"Su expediente {expediente.codigo} tiene observaciones (ronda {ronda}).",
                expediente, etapa_id,
            )
            return [o for o in self.d.repositorio.observaciones(expediente.id) if o.id in ids]

        return self._en_transaccion(actor, "REGISTRAR_OBSERVACION", expediente_id, operar)


class LevantarObservacion(CasoExpediente):
    def ejecutar(
        self, actor: Actor, observacion_id: UUID, comentario: str = "",
        documento_id: UUID | None = None,
    ) -> ObservacionDatos:
        observacion = self.d.repositorio.observacion(observacion_id)
        if observacion is None:
            raise NoEncontrado("La observación no existe.")

        def operar() -> ObservacionDatos:
            expediente = self._obtener(observacion.expediente_id, bloquear=True)
            self._exigir(actor, Accion.SUBSANAR_OBSERVACION, expediente)
            subproceso = None
            if observacion.subproceso_id is not None:
                subproceso = self._seleccionar(
                    expediente, observacion.subproceso_id, actor, bloquear=True
                )
            actual = self.d.repositorio.observacion(observacion_id)
            if actual is None or actual.estado == "LEVANTADA":
                raise Conflicto(
                    "La observación ya está levantada.", codigo="OBSERVACION_YA_LEVANTADA"
                )
            if documento_id is not None:
                documento = self.d.repositorio.documento(documento_id)
                if documento is None or documento.expediente_id != expediente.id:
                    raise ReglaNegocioViolada(
                        "El documento no pertenece al expediente.", codigo="DATOS_INVALIDOS",
                        campos={"documento_id": ["Documento no válido."]},
                    )
            self.d.repositorio.levantar_observacion(
                observacion_id, en=self.d.reloj.ahora(), comentario=comentario.strip(),
                documento_id=documento_id,
            )
            self._auditar(
                actor, "OBSERVACION_LEVANTADA", expediente.id,
                {
                    "observacion_id": str(observacion_id), "etapa": actual.etapa_codigo,
                    "subproceso_id": str(subproceso.id) if subproceso else None,
                    "documento_id": str(documento_id) if documento_id else None,
                },
                entidad="Observacion", entidad_id=observacion_id,
            )
            resultado = self.d.repositorio.observacion(observacion_id)
            assert resultado is not None
            return resultado

        return self._en_transaccion(
            actor, "LEVANTAR_OBSERVACION", observacion.expediente_id, operar
        )


class RegistrarDecision(CasoExpediente):
    """Registro documental de la decisión de la autoridad (FR-007, FR-008; research R2, R4)."""

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, tipo: str, resultado: str, documento_id: UUID,
        subproceso_id: UUID | None = None, campos: Mapping[str, Any] | None = None,
    ) -> UUID:
        campos = dict(campos or {})
        if resultado not in RESULTADOS:
            raise ReglaNegocioViolada(
                "El resultado debe ser FAVORABLE o DESFAVORABLE.", codigo="DATOS_INVALIDOS",
                campos={"resultado": ["Valor no válido."]},
            )

        def operar() -> UUID:
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, Accion.REGISTRAR_DECISION, expediente)
            procedimiento = expediente.procedimiento
            definicion = self.d.registro.definicion(procedimiento)
            self.d.registro.validar_vocabulario(procedimiento, Vocabulario.DECISION, tipo)
            manejador = self.d.registro.manejador(procedimiento, tipo)
            admitidos = manejador.campos_adicionales if manejador else frozenset()
            sobrantes = sorted(set(campos) - admitidos)
            if sobrantes:
                raise ReglaNegocioViolada(
                    "Se enviaron campos que este tipo de decisión no admite.",
                    codigo="CAMPO_NO_ADMITIDO",
                    campos={c: ["Campo no admitido para este tipo."] for c in sobrantes},
                )
            if definicion.requiere_manejador(tipo) and manejador is None:
                raise Conflicto(
                    "Este tipo de decisión necesita un manejador que no está inscrito.",
                    codigo="MANEJADOR_NO_REGISTRADO",
                )
            subproceso = self._seleccionar(expediente, subproceso_id, actor, bloquear=True)
            objetivo = self._objetivo(expediente, subproceso)
            regla = definicion.regla_decision(tipo, objetivo.clave)
            if regla is None:
                raise TransicionNoPermitida(
                    "Este tipo de decisión no se admite en esta fase del expediente."
                )
            if actor.rol not in regla.roles:
                raise AccesoDenegado(
                    "El procedimiento no admite que su rol registre este tipo de decisión."
                )
            if objetivo.estado not in regla.estados:
                raise TransicionNoPermitida(
                    "Este tipo de decisión no se admite en el estado actual."
                )
            documento = self.d.repositorio.documento(documento_id)
            if (
                documento is None or documento.expediente_id != expediente.id
                or documento.clase not in CLASES_EMITIDAS
                or not documento.numero or documento.fecha_emision is None
            ):
                raise ReglaNegocioViolada(
                    "El documento debe ser un documento emitido del expediente, con número y "
                    "fecha.", codigo="DOCUMENTO_DECISION_INVALIDO",
                    campos={"documento_id": ["Documento no válido para una decisión."]},
                )
            if objetivo.etapa_id is None:
                raise TransicionNoPermitida("El estado actual no tiene una etapa en curso.")
            etapa = self.d.repositorio.etapa(objetivo.etapa_id)
            assert etapa is not None
            contexto = ContextoDecision(
                expediente, subproceso, etapa, tipo, resultado, documento_id, actor
            )
            if manejador is not None:
                manejador.validar(contexto, campos)
            decision_id = self.d.repositorio.crear_decision(
                expediente_id=expediente.id, etapa_id=etapa.id, tipo=tipo, resultado=resultado,
                documento_id=documento_id, registrada_por_id=actor.usuario_id,
                rol_activo=actor.rol, registrada_en=self.d.reloj.ahora(),
            )
            resumen: dict[str, Any] = {
                "tipo": tipo, "resultado": resultado, "documento_id": str(documento_id),
                "etapa": etapa.codigo,
                "subproceso_id": str(subproceso.id) if subproceso else None,
            }
            transicion = objetivo.maquina.transicion_por_decision(objetivo.estado, tipo, resultado)
            if transicion is not None:
                cambio = self._aplicar(actor, expediente, objetivo, transicion)
                resumen["estado"] = cambio.resumen["estado"]
            if manejador is not None:
                manejador.aplicar(contexto, decision_id, campos)
            self._auditar(
                actor, "DECISION_REGISTRADA", expediente.id, resumen,
                entidad="Decision", entidad_id=decision_id,
            )
            self._notificar(
                self._estudiantes(expediente, subproceso), "DECISION",
                f"Se registró una decisión ({tipo}) en su expediente {expediente.codigo}.",
                expediente, etapa.id,
            )
            return decision_id

        return self._en_transaccion(actor, "REGISTRAR_DECISION", expediente_id, operar)


class AdjuntarDocumento(CasoExpediente):
    """Requisitos (con versiones) y documentos emitidos (data-model §3, "Versiones")."""

    def ejecutar(
        self, actor: Actor, expediente_id: UUID, clase: str, *, archivo: ArchivoNuevo | None,
        subproceso_id: UUID | None = None, tipo_requisito: str | None = None,
        datos: Mapping[str, Any] | None = None, numero: str = "",
        fecha_emision: date | None = None,
    ) -> DocumentoDatos:
        accion = self._accion_de(clase)

        def operar() -> DocumentoDatos:
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, accion, expediente)
            subproceso = self._seleccionar(expediente, subproceso_id, actor, bloquear=True)
            objetivo = self._objetivo(expediente, subproceso)
            requisito = self._validar(expediente, subproceso, objetivo, clase, archivo, datos,
                                      tipo_requisito, numero, fecha_emision)
            guardado = (
                self.d.almacen.guardar(archivo.contenido, archivo.nombre) if archivo else None
            )
            anterior = None
            if requisito is not None:
                anterior = self.d.repositorio.requisito_vigente(
                    expediente.id, subproceso.id if subproceso else None, int(requisito["id"])
                )
            documento_id = self.d.repositorio.crear_documento(
                NuevoDocumento(
                    expediente_id=expediente.id,
                    subproceso_id=subproceso.id if subproceso else None,
                    clase=clase,
                    tipo_requisito_id=int(requisito["id"]) if requisito else None,
                    archivo=guardado.ruta if guardado else "",
                    nombre_archivo=archivo.nombre if archivo else "",
                    tipo_contenido=guardado.tipo_contenido if guardado else "",
                    sha256=guardado.sha256 if guardado else "",
                    numero=numero.strip(),
                    fecha_emision=fecha_emision,
                    datos=dict(datos) if datos else None,
                    verificacion_externa=(
                        "PENDIENTE"
                        if requisito and requisito["tipo_dato"] == "VERIFICACION_EXTERNA"
                        else ""
                    ),
                    subido_por_id=actor.usuario_id,
                ),
                reemplaza_a=anterior.id if anterior else None,
            )
            self._auditar(
                actor, "DOCUMENTO_ADJUNTADO", expediente.id,
                {
                    "clase": clase, "documento_id": str(documento_id),
                    "tipo_requisito": requisito["codigo"] if requisito else None,
                    "reemplaza_a": str(anterior.id) if anterior else None,
                    "subproceso_id": str(subproceso.id) if subproceso else None,
                },
                entidad="Documento", entidad_id=documento_id,
            )
            documento = self.d.repositorio.documento(documento_id)
            assert documento is not None
            return documento

        return self._en_transaccion(actor, "ADJUNTAR_DOCUMENTO", expediente_id, operar)

    @staticmethod
    def _accion_de(clase: str) -> Accion:
        if clase == "REQUISITO":
            return Accion.ADJUNTAR_DOCUMENTO
        if clase == "CONSTANCIA_RECEPCION":
            return Accion.REGISTRAR_RECEPCION_FISICA
        if clase in CLASES_EMITIDAS:
            return Accion.REGISTRAR_DECISION
        raise ReglaNegocioViolada(
            "Clase de documento no válida.", codigo="DATOS_INVALIDOS",
            campos={"clase": ["Valor no válido."]},
        )

    def _validar(
        self, expediente: ExpedienteDatos, subproceso: SubprocesoDatos | None,
        objetivo: Objetivo, clase: str, archivo: ArchivoNuevo | None,
        datos: Mapping[str, Any] | None, tipo_requisito: str | None, numero: str,
        fecha_emision: date | None,
    ) -> dict[str, Any] | None:
        maquina, estado = objetivo.maquina, objetivo.estado
        if maquina.es_final(estado):
            raise TransicionNoPermitida("El expediente está cerrado.")
        if clase != "REQUISITO":
            if clase in CLASES_EMITIDAS and (not numero.strip() or fecha_emision is None):
                raise ReglaNegocioViolada(
                    "Un documento emitido necesita número y fecha de emisión.",
                    codigo="DATOS_INVALIDOS",
                    campos={"numero": ["Obligatorio."], "fecha_emision": ["Obligatoria."]},
                )
            if archivo is None:
                raise ReglaNegocioViolada(
                    "Adjunte el archivo.", codigo="DATOS_INVALIDOS",
                    campos={"archivo": ["Obligatorio."]},
                )
            return None
        # Requisitos: solo antes de enviar o al subsanar (estado con envío o subsanación).
        tipos = {t.tipo for t in maquina.transiciones if t.origen == estado}
        if not tipos & {TipoTransicion.ENVIO, TipoTransicion.SUBSANACION}:
            raise TransicionNoPermitida("El estado actual no admite cargar requisitos.")
        tipo_sub = subproceso.tipo if subproceso else ""
        requisito = next(
            (
                r for r in expediente.parametros_congelados.get("requisitos", [])
                if r["codigo"] == tipo_requisito and (r.get("subproceso") or "") == tipo_sub
            ),
            None,
        )
        if requisito is None:
            raise ReglaNegocioViolada(
                "El requisito no corresponde a este expediente.", codigo="DATOS_INVALIDOS",
                campos={"tipo_requisito": ["Requisito no válido."]},
            )
        if requisito["tipo_dato"] == "DATO":
            if not datos:
                raise ReglaNegocioViolada(
                    "Indique los datos del requisito.", codigo="DATOS_INVALIDOS",
                    campos={"datos": ["Obligatorio."]},
                )
        elif archivo is None:
            raise ReglaNegocioViolada(
                "Adjunte el archivo del requisito.", codigo="DATOS_INVALIDOS",
                campos={"archivo": ["Obligatorio."]},
            )
        return dict(requisito)


class DescargarDocumento(CasoExpediente):
    """Verifica permisos y audita la descarga (la descarga no aparece en el historial)."""

    def ejecutar(self, actor: Actor, documento_id: UUID) -> tuple[DocumentoDatos, BinaryIO]:
        documento = self.d.repositorio.documento(documento_id)
        if documento is None or not documento.archivo:
            raise NoEncontrado("El documento no existe.")

        def operar() -> tuple[DocumentoDatos, BinaryIO]:
            expediente = self._obtener(documento.expediente_id)
            self._exigir(actor, Accion.CONSULTAR_EXPEDIENTE, expediente)
            if documento.subproceso_id is not None:
                self._seleccionar(expediente, documento.subproceso_id, actor)
            contenido = self.d.almacen.abrir(documento.archivo)
            self._auditar(
                actor, "DOCUMENTO_DESCARGADO", expediente.id,
                {"documento_id": str(documento.id), "clase": documento.clase},
                entidad="Documento", entidad_id=documento.id,
            )
            return documento, contenido

        return self._en_transaccion(actor, "DESCARGAR_DOCUMENTO", documento.expediente_id, operar)


class ReintentarVerificacionExterna(CasoExpediente):
    """Reintento genérico: delega en el verificador inscrito para el requisito (research R2)."""

    REINTENTABLES = frozenset({"PENDIENTE", "NO_DISPONIBLE"})

    def ejecutar(self, actor: Actor, documento_id: UUID) -> DocumentoDatos:
        documento = self.d.repositorio.documento(documento_id)
        if documento is None:
            raise NoEncontrado("El documento no existe.")

        def operar() -> DocumentoDatos:
            expediente = self._obtener(documento.expediente_id, bloquear=True)
            if not (
                self._puede(actor, Accion.ADJUNTAR_DOCUMENTO, expediente)
                or self._puede(actor, Accion.REVISAR_DOCUMENTACION, expediente)
            ):
                raise AccesoDenegado("No tiene permiso para esta acción sobre este expediente.")
            actual = self.d.repositorio.documento(documento_id)
            assert actual is not None
            if actual.verificacion_externa not in self.REINTENTABLES or not actual.tipo_requisito:
                raise Conflicto(
                    "El documento no requiere verificación externa o ya está verificado.",
                    codigo="VERIFICACION_NO_APLICA",
                )
            verificador = self.d.registro.verificador(actual.tipo_requisito)
            try:
                resultado = verificador.verificar(actual)
            except ServicioExternoNoDisponible:
                resultado = "NO_DISPONIBLE"
            if resultado not in ("VERIFICADO", "RECHAZADO", "NO_DISPONIBLE"):
                raise ValueError(f"Resultado de verificación no válido: {resultado}")
            self.d.repositorio.actualizar_verificacion(documento_id, resultado)
            self._auditar(
                actor, "VERIFICACION_REINTENTADA", expediente.id,
                {"documento_id": str(documento_id), "resultado": resultado},
                entidad="Documento", entidad_id=documento_id,
            )
            nuevo = self.d.repositorio.documento(documento_id)
            assert nuevo is not None
            return nuevo

        return self._en_transaccion(
            actor, "REINTENTAR_VERIFICACION", documento.expediente_id, operar
        )


# --- Consultas -----------------------------------------------------------------------------------


class ConsultarBandeja(CasoExpediente):
    """Bandeja por rol activo y ámbito (FR-004): una fila por subproceso abierto si hay varios."""

    def ejecutar(self, actor: Actor, filtro: FiltroBandeja) -> tuple[int, list[FilaBandeja]]:
        if not puede(actor.asignacion, Accion.CONSULTAR_EXPEDIENTE):
            raise AccesoDenegado("El rol activo no puede consultar expedientes.")
        if filtro.subproceso:
            self._validar_subproceso(filtro.subproceso, filtro.procedimiento)
        return self.d.repositorio.bandeja(
            ambito_de(actor, self.d.registro), filtro, self.d.reloj.ahora()
        )


    def _validar_subproceso(self, subproceso: str, procedimiento: str | None) -> None:
        """Vocabulario extensible (research R2): un tipo de subproceso que ningún procedimiento
        (o el procedimiento filtrado) inscribe responde 400 TIPO_NO_REGISTRADO."""
        candidatos = [procedimiento] if procedimiento else self.d.registro.procedimientos()
        for clave in candidatos:
            try:
                self.d.registro.validar_vocabulario(clave, Vocabulario.SUBPROCESO, subproceso)
                return
            except ReglaNegocioViolada:
                continue
        raise ReglaNegocioViolada(
            f"La fase {subproceso} no está registrada.", codigo="TIPO_NO_REGISTRADO",
            campos={"subproceso": [f"{subproceso} no está registrado."]},
        )


def ambito_de(actor: Actor, registro: RegistroProcedimientos) -> AmbitoConsulta:
    asignacion = actor.asignacion
    rol = Rol(asignacion.rol)
    if rol in ROLES_INSTITUCIONALES:
        return AmbitoConsulta(institucional=True)
    if rol in ROLES_POR_FACULTAD:
        return AmbitoConsulta(facultad_id=asignacion.facultad_id or -1)
    if rol is Rol.DIRECTOR_ESCUELA:
        return AmbitoConsulta(escuela_id=asignacion.escuela_id or -1)
    if rol is Rol.ESTUDIANTE:
        return AmbitoConsulta(integrante_usuario_id=actor.usuario_id)
    ids: frozenset[UUID] = frozenset()
    for participantes in registro.todos_los_participantes():
        ids |= participantes.expedientes_de(actor.usuario_id, rol.value)
    return AmbitoConsulta(expediente_ids=ids)


class ConsultarDetalle(CasoExpediente):
    """Etapa actual, completadas, observaciones pendientes, acciones disponibles, documentos y
    avisos normativos (FR-003)."""

    def ejecutar(self, actor: Actor, expediente_id: UUID) -> DetalleExpediente:
        def operar() -> DetalleExpediente:
            expediente = self._obtener(expediente_id)
            self._exigir(actor, Accion.CONSULTAR_EXPEDIENTE, expediente)
            return self._detalle(actor, expediente)

        return self._en_transaccion(actor, "CONSULTAR_EXPEDIENTE", expediente_id, operar)

    def _visibles(
        self, actor: Actor, subprocesos: list[SubprocesoDatos]
    ) -> list[SubprocesoDatos]:
        if actor.rol != Rol.ESTUDIANTE.value:
            return subprocesos
        return [s for s in subprocesos if s.integrante_usuario_id in (None, actor.usuario_id)]

    def _por_validar(self, expediente: ExpedienteDatos) -> Mapping[str, str]:
        try:
            return self.d.registro.definicion(expediente.procedimiento).requisitos_por_validar
        except Conflicto:
            return {}

    def _detalle(self, actor: Actor, expediente: ExpedienteDatos) -> DetalleExpediente:
        repo = self.d.repositorio
        subprocesos = self._visibles(actor, repo.subprocesos(expediente.id))
        visibles = {s.id for s in subprocesos}

        def visible(subproceso_id: UUID | None) -> bool:
            return subproceso_id is None or subproceso_id in visibles

        etapas = [e for e in repo.etapas(expediente.id) if visible(e.subproceso_id)]
        documentos = [d for d in repo.documentos(expediente.id) if visible(d.subproceso_id)]
        recepciones = [r for r in repo.recepciones(expediente.id) if visible(r.subproceso_id)]
        pendientes = [
            o for o in repo.observaciones(expediente.id)
            if o.estado == "PENDIENTE" and visible(o.subproceso_id)
        ]
        etapa_actual = next((e for e in etapas if e.id == expediente.etapa_actual_id), None)
        return DetalleExpediente(
            expediente=expediente,
            etapa_actual=etapa_actual,
            numero_expediente_oficial=recepciones[-1].numero_expediente_oficial
            if recepciones else None,
            subprocesos=subprocesos,
            etapas=etapas,
            requisitos=self._requisitos(
                expediente, subprocesos, documentos, self._por_validar(expediente)
            ),
            observaciones_pendientes=pendientes,
            acciones_disponibles=self._acciones(actor, expediente, subprocesos),
            recepciones=recepciones,
            documentos=documentos,
            avisos_normativos=[a.descripcion for a in avisos_para(expediente.procedimiento)],
            ahora=self.d.reloj.ahora(),
        )

    @staticmethod
    def _requisitos(
        expediente: ExpedienteDatos, subprocesos: list[SubprocesoDatos],
        documentos: list[DocumentoDatos], por_validar: Mapping[str, str] | None = None,
    ) -> list[RequisitoEstado]:
        por_validar = por_validar or {}
        resultado = []
        for r in expediente.parametros_congelados.get("requisitos", []):
            tipo = r.get("subproceso") or ""
            destinos: list[SubprocesoDatos | None] = (
                [s for s in subprocesos if s.tipo == tipo] if tipo else [None]
            )
            for subproceso in destinos:
                sub_id = subproceso.id if subproceso else None
                documento = next(
                    (
                        d for d in documentos
                        if d.clase == "REQUISITO" and d.vigente
                        and d.tipo_requisito_id == r["id"] and d.subproceso_id == sub_id
                    ),
                    None,
                )
                resultado.append(RequisitoEstado(
                    r["codigo"], r["descripcion"], r["articulo"], bool(r["obligatorio"]),
                    documento is not None, documento, sub_id, str(r.get("tipo_dato", "")),
                    por_validar.get(r["codigo"], ""),
                ))
        return resultado

    def _acciones(
        self, actor: Actor, expediente: ExpedienteDatos, subprocesos: list[SubprocesoDatos]
    ) -> list[AccionDisponible]:
        try:
            definicion = self.d.registro.definicion(expediente.procedimiento)
        except Conflicto:
            return []
        objetivos: list[Objetivo] = []
        if definicion.maquina is not None:
            objetivos.append(self._objetivo(expediente, None))
        objetivos += [
            self._objetivo(expediente, s) for s in subprocesos
            if s.abierto and s.tipo in definicion.subprocesos
        ]
        acciones = []
        for objetivo in objetivos:
            sub_id = objetivo.subproceso.id if objetivo.subproceso else None
            if objetivo.estado not in objetivo.maquina.estados:
                continue
            for t in objetivo.maquina.disponibles(objetivo.estado, actor.rol):
                if self._puede(actor, ACCION_POR_TIPO[t.tipo], expediente):
                    acciones.append(AccionDisponible(
                        t.accion, t.etiqueta or t.accion, sub_id, tipo=t.tipo.value
                    ))
            for regla in definicion.decisiones:
                if (
                    regla.maquina == objetivo.clave and actor.rol in regla.roles
                    and objetivo.estado in regla.estados
                    and self._puede(actor, Accion.REGISTRAR_DECISION, expediente)
                ):
                    acciones.append(AccionDisponible(
                        "REGISTRAR_DECISION", f"Registrar decisión {regla.tipo}", sub_id,
                        regla.tipo, tipo="DECISION",
                    ))
        return acciones


def vencida(etapa: EtapaDatos | None, ahora: datetime) -> bool:
    return etapa is not None and esta_vencida(etapa.vence, etapa.estado, ahora)


class ConsultarHistorial(CasoExpediente):
    """Historial visible (research R4): eventos del trámite, sin datos técnicos; al estudiante
    no le muestra quién actuó, salvo él mismo."""

    def ejecutar(self, actor: Actor, expediente_id: UUID) -> list[EventoHistorial]:
        def operar() -> list[EventoHistorial]:
            expediente = self._obtener(expediente_id)
            self._exigir(actor, Accion.CONSULTAR_EXPEDIENTE, expediente)
            registros = [
                r for r in self.d.historial.registros(expediente.id)
                if r.accion in EVENTOS_VISIBLES
            ]
            es_estudiante = actor.rol == Rol.ESTUDIANTE.value
            if es_estudiante:
                visibles = {
                    s.id for s in self.d.repositorio.subprocesos(expediente.id)
                    if s.integrante_usuario_id in (None, actor.usuario_id)
                }
                registros = [
                    r for r in registros
                    if not r.resumen.get("subproceso_id")
                    or UUID(str(r.resumen["subproceso_id"])) in visibles
                ]
            nombres = self.d.directorio.nombres(
                [r.usuario_id for r in registros if r.usuario_id is not None]
            )
            return [self._evento(r, actor, es_estudiante, nombres) for r in registros]

        return self._en_transaccion(actor, "CONSULTAR_HISTORIAL", expediente_id, operar)

    @staticmethod
    def _evento(
        registro: RegistroVisible, actor: Actor, es_estudiante: bool, nombres: dict[UUID, str]
    ) -> EventoHistorial:
        resumen = registro.resumen
        partes = [EVENTOS_VISIBLES[registro.accion]]
        estado = resumen.get("estado")
        if isinstance(estado, Mapping) and estado.get("antes") != estado.get("despues"):
            partes.append(f"de {estado.get('antes')} a {estado.get('despues')}")
        for clave in ("tipo", "resultado", "clase"):
            if resumen.get(clave):
                partes.append(str(resumen[clave]))
        if resumen.get("ronda"):
            partes.append(f"ronda {resumen['ronda']}")
        mostrar = not es_estudiante or registro.usuario_id == actor.usuario_id
        nombre = nombres.get(registro.usuario_id) if registro.usuario_id else None
        return EventoHistorial(
            fecha_hora=registro.fecha_hora,
            evento=registro.accion,
            descripcion=": ".join([partes[0], ", ".join(partes[1:])]) if partes[1:]
            else partes[0],
            rol_activo=registro.rol_activo,
            actor=nombre if mostrar else None,
            etapa=str(resumen["etapa"]) if resumen.get("etapa") else None,
            subproceso_id=str(resumen["subproceso_id"]) if resumen.get("subproceso_id") else None,
            documento_id=str(resumen["documento_id"]) if resumen.get("documento_id") else None,
        )


class ConsultarAuditoria(CasoExpediente):
    """Auditoría técnica completa del expediente: exige CONSULTAR_AUDITORIA (research R4)."""

    def ejecutar(self, actor: Actor, expediente_id: UUID) -> list[RegistroVisible]:
        def operar() -> list[RegistroVisible]:
            expediente = self._obtener(expediente_id)
            self._exigir(actor, Accion.CONSULTAR_AUDITORIA, expediente)
            return self.d.historial.registros(expediente.id)

        return self._en_transaccion(actor, "CONSULTAR_AUDITORIA", expediente_id, operar)
