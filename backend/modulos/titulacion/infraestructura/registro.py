"""Inscripción de TITULACION_TESIS en el núcleo de expedientes (T103, T106; research R2, R18).

Lo llama `TitulacionConfig.ready()`. `expedientes` nunca importa `titulacion`.

- Máquinas de los subprocesos PROYECTO, EJECUCION, SUSTENTACION y TRAMITE_TITULO.
- Efectos posteriores (misma transacción que la transición):
  envío del proyecto → EN_PROYECTO; inscripción → concluye PROYECTO, abre EJECUCION, EN_EJECUCION;
  aprobación de la tesis → abre SUSTENTACION, EN_SUSTENTACION; acto resolutivo de la
  sustentación → abre un TRAMITE_TITULO por integrante, EN_TRAMITE_TITULO; acuerdo del Consejo
  Universitario en el último trámite de título → CONCLUIDO.
- Manejadores de decisión: NOMINACION_JURADO (miembros, presidente y justificación, verificados
  con el servicio de personal docente), APROBACION_SUSTENTACION (URL del repositorio) y
  RESOLUCION_CAMBIO (aplica una solicitud de cambio de asesor o de jurado; sin transición).
- Verificadores: recibos (pagos) y análisis de originalidad del proyecto y de la tesis
  (reintento genérico).
- Participantes: el asesor y los miembros vigentes del jurado.
"""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from django.utils import timezone

from modulos.compartido.dominio.errores import ReglaNegocioViolada
from modulos.expedientes.aplicacion.puertos import (
    ContextoDecision,
    ContextoEfecto,
    DefinicionProcedimiento,
    EfectoInscrito,
    ReglaDecision,
)
from modulos.expedientes.aplicacion.registro import REGISTRO, RegistroProcedimientos
from modulos.integraciones.infraestructura.docentes import PersonalDocenteHttp

from ..aplicacion.casos_uso import verificar_docente
from ..dominio import procedimiento as p
from ..dominio.requisitos import CONCEPTO_RECIBO, POR_VALIDAR
from ..dominio.roles import DECANO, PERSONAL
from ..ejecucion.dominio import maquina as ejecucion
from ..proyecto.dominio import maquina as proyecto
from ..proyecto.dominio.reglas import DocenteVerificado, validar_jurado
from ..proyecto.infraestructura.modelos import Jurado, MiembroJurado, ProyectoTesis
from ..sustentacion.dominio import maquina as sustentacion
from ..tramite_titulo.dominio import maquina as titulo
from . import gestion
from .repositorio import RepositorioTitulacionOrm
from .verificadores import VerificadorReciboTitulacion

RESOLUCION_CAMBIO = "RESOLUCION_CAMBIO"
# Quién registra el acto resolutivo del cambio: el Decano (Art. 18, 33) o, como registro
# documental, el Personal administrativo de la facultad (research R4).
REGISTRAN_CAMBIO = frozenset({DECANO, PERSONAL})
TIPOS_NOTIFICACION = frozenset({"SOLICITUD_CAMBIO", "RETIRO_INTEGRANTE", "ORIGINALIDAD"})


class CambiarEstadoGeneral:
    def __init__(self, estado: str) -> None:
        self.estado = estado

    def aplicar(self, contexto: ContextoEfecto) -> None:
        contexto.cambiar_estado_general(self.estado)


class PasarAFase:
    """Concluye el subproceso actual, abre el siguiente y cambia el estado general."""

    def __init__(self, siguiente: str, estado: str, *, por_integrante: bool = False) -> None:
        self.siguiente = siguiente
        self.estado = estado
        self.por_integrante = por_integrante

    def aplicar(self, contexto: ContextoEfecto) -> None:
        if contexto.subproceso_id is not None:
            contexto.concluir_subproceso(contexto.subproceso_id)
        if self.por_integrante:
            for integrante in contexto.integrantes():
                contexto.abrir_subproceso(self.siguiente, integrante.id)
        else:
            contexto.abrir_subproceso(self.siguiente)
        contexto.cambiar_estado_general(self.estado)


class InscribirProyecto(PasarAFase):
    def aplicar(self, contexto: ContextoEfecto) -> None:
        ProyectoTesis.objects.filter(expediente_id=contexto.expediente_id).update(
            inscrito_en=timezone.now()
        )
        super().aplicar(contexto)


class ConcluirSiTerminanLosTramites:
    def aplicar(self, contexto: ContextoEfecto) -> None:
        tramites = [s for s in contexto.subprocesos() if s.tipo == titulo.SUBPROCESO]
        if tramites and all(not s.abierto for s in tramites):
            contexto.cambiar_estado_general(p.CONCLUIDO)


class ManejadorNominacion:
    """Registra el jurado con la decisión NOMINACION_JURADO (FR-013; Art. 16, 20)."""

    campos_adicionales = frozenset({"miembros", "presidente_id", "justificacion_contratados"})

    def __init__(self) -> None:
        self.repo = RepositorioTitulacionOrm()
        # Docentes verificados en `validar`, por expediente (bloqueado durante la transacción).
        self._verificados: dict[UUID, list[DocenteVerificado]] = {}

    def _miembros(self, campos: Mapping[str, Any]) -> list[UUID]:
        try:
            return [UUID(str(m)) for m in campos.get("miembros") or []]
        except ValueError:
            raise ReglaNegocioViolada(
                "Los miembros deben ser identificadores de docentes.",
                codigo="DATOS_INVALIDOS",
                campos={"miembros": ["Identificador no válido."]},
            ) from None

    def validar(self, contexto: ContextoDecision, campos: Mapping[str, Any]) -> None:
        expediente_id = contexto.expediente.id
        if Jurado.objects.filter(expediente_id=expediente_id).exists():
            raise ReglaNegocioViolada("El jurado ya fue nominado.", codigo="JURADO_YA_NOMINADO")
        ids = self._miembros(campos)
        if "presidente_id" not in campos or not ids:
            raise ReglaNegocioViolada(
                "Registre la nominación desde el formulario del jurado: indique los tres "
                "miembros y el presidente.",
                codigo="DATOS_INVALIDOS",
                campos={"miembros": ["Obligatorio."], "presidente_id": ["Obligatorio."]},
            )
        proyecto_tesis = ProyectoTesis.objects.get(expediente_id=expediente_id)
        personal = PersonalDocenteHttp()
        verificados = []
        for usuario_id in ids:
            cuenta = self.repo.docente(usuario_id)
            if cuenta is None:
                raise ReglaNegocioViolada(
                    "Uno de los miembros no es un docente registrado.",
                    codigo="DATOS_INVALIDOS",
                    campos={"miembros": ["Docente no válido."]},
                )
            verificados.append(verificar_docente(personal, cuenta))
        validar_jurado(
            verificados,
            UUID(str(campos["presidente_id"])),
            proyecto_tesis.asesor_id,
            str(campos.get("justificacion_contratados") or ""),
        )
        self._verificados[expediente_id] = verificados

    def aplicar(
        self, contexto: ContextoDecision, decision_id: UUID, campos: Mapping[str, Any]
    ) -> None:
        proyecto_tesis = ProyectoTesis.objects.get(expediente_id=contexto.expediente.id)
        presidente = UUID(str(campos["presidente_id"]))
        jurado = Jurado.objects.create(
            expediente_id=contexto.expediente.id,
            acto_nominacion_id=contexto.documento_id,
            nominado_en=timezone.now(),
            justificacion_contratados=str(campos.get("justificacion_contratados") or ""),
        )
        for docente in self._verificados.pop(contexto.expediente.id):
            MiembroJurado.objects.create(
                jurado=jurado,
                docente_id=docente.usuario_id,
                cargo="PRESIDENTE" if docente.usuario_id == presidente else "MIEMBRO",
                es_asesor=docente.usuario_id == proyecto_tesis.asesor_id,
                verificacion_docente=docente.constancia(),
            )


class ManejadorAprobacionSustentacion:
    """El acto resolutivo de aprobación registra la URL de la tesis en el repositorio
    (Disposición Novena)."""

    campos_adicionales = frozenset({"url_repositorio"})

    def validar(self, contexto: ContextoDecision, campos: Mapping[str, Any]) -> None:
        url = str(campos.get("url_repositorio") or "").strip()
        if contexto.resultado == "FAVORABLE" and not url.startswith(("http://", "https://")):
            raise ReglaNegocioViolada(
                "Indique la URL de la tesis en el repositorio institucional.",
                codigo="DATOS_INVALIDOS",
                campos={"url_repositorio": ["URL obligatoria."]},
            )

    def aplicar(
        self, contexto: ContextoDecision, decision_id: UUID, campos: Mapping[str, Any]
    ) -> None:
        url = str(campos.get("url_repositorio") or "").strip()
        if url:
            ProyectoTesis.objects.filter(expediente_id=contexto.expediente.id).update(
                url_repositorio=url
            )


class ManejadorResolucionCambio:
    """RESOLUCION_CAMBIO (FR-022): exige `solicitud_cambio_id`; si es favorable, también el
    docente que designa el acto resolutivo (`nuevo_docente_id`)."""

    campos_adicionales = frozenset(
        {"solicitud_cambio_id", "nuevo_docente_id", "justificacion_contratados"}
    )

    def __init__(self) -> None:
        self._validados: dict[UUID, Any] = {}

    def validar(self, contexto: ContextoDecision, campos: Mapping[str, Any]) -> None:
        if not campos.get("solicitud_cambio_id"):
            raise ReglaNegocioViolada(
                "Indique la solicitud de cambio que resuelve el acto.",
                codigo="SOLICITUD_CAMBIO_REQUERIDA",
                campos={"solicitud_cambio_id": ["Obligatorio."]},
            )
        self._validados[contexto.expediente.id] = gestion.resolucion_cambio().validar(
            contexto.expediente.id, contexto.resultado, campos
        )

    def aplicar(
        self, contexto: ContextoDecision, decision_id: UUID, campos: Mapping[str, Any]
    ) -> None:
        gestion.resolucion_cambio().aplicar(
            contexto.actor,
            contexto.expediente.id,
            self._validados.pop(contexto.expediente.id),
            contexto.resultado,
            contexto.documento_id,
            decision_id,
        )


def _reglas_cambio() -> tuple[ReglaDecision, ...]:
    """El cambio se resuelve en cualquier estado en curso del proyecto (ya enviado), de la
    ejecución o de la sustentación; no produce transición."""
    reglas = []
    for clave, maquina in (
        (proyecto.SUBPROCESO, proyecto.maquina_proyecto()),
        (ejecucion.SUBPROCESO, ejecucion.maquina_ejecucion()),
        (sustentacion.SUBPROCESO, sustentacion.maquina_sustentacion()),
    ):
        estados = frozenset(
            e for e in maquina.estados if not maquina.es_final(e) and e != "BORRADOR"
        )
        reglas.append(
            ReglaDecision(RESOLUCION_CAMBIO, REGISTRAN_CAMBIO, estados, clave, True)
        )
    return tuple(reglas)


class ParticipantesTitulacion:
    def participantes(self, expediente_id: UUID, rol: str) -> frozenset[UUID]:
        if rol == "ASESOR":
            return frozenset(
                ProyectoTesis.objects.filter(expediente_id=expediente_id).values_list(
                    "asesor_id", flat=True
                )
            )
        if rol == "JURADO":
            return frozenset(
                MiembroJurado.objects.filter(
                    jurado__expediente_id=expediente_id, vigente=True
                ).values_list("docente_id", flat=True)
            )
        return frozenset()

    def expedientes_de(self, usuario_id: UUID, rol: str) -> frozenset[UUID]:
        if rol == "ASESOR":
            return frozenset(
                ProyectoTesis.objects.filter(asesor_id=usuario_id).values_list(
                    "expediente_id", flat=True
                )
            )
        if rol == "JURADO":
            return frozenset(
                MiembroJurado.objects.filter(docente_id=usuario_id, vigente=True).values_list(
                    "jurado__expediente_id", flat=True
                )
            )
        return frozenset()


def _reglas(
    clave: str,
    registran: Mapping[str, frozenset[str]],
    estados: Mapping[str, str],
    con_manejador: frozenset[str] = frozenset(),
) -> tuple[ReglaDecision, ...]:
    return tuple(
        ReglaDecision(
            tipo,
            registran[tipo],
            frozenset({estados[tipo]}),
            clave,
            requiere_manejador=tipo in con_manejador,
        )
        for tipo in registran
    )


def definicion_titulacion() -> DefinicionProcedimiento:
    return DefinicionProcedimiento(
        p.PROCEDIMIENTO,
        subprocesos={
            proyecto.SUBPROCESO: proyecto.maquina_proyecto(),
            ejecucion.SUBPROCESO: ejecucion.maquina_ejecucion(),
            sustentacion.SUBPROCESO: sustentacion.maquina_sustentacion(),
            titulo.SUBPROCESO: titulo.maquina_tramite_titulo(),
        },
        estado_general_inicial=p.BORRADOR,
        estados_generales=p.ESTADOS_GENERALES,
        estados_generales_finales=p.ESTADOS_GENERALES_FINALES,
        decisiones=(
            *_reglas(
                proyecto.SUBPROCESO,
                proyecto.REGISTRAN,
                proyecto.ESTADOS_DECISION,
                frozenset({proyecto.NOMINACION}),
            ),
            *_reglas(ejecucion.SUBPROCESO, ejecucion.REGISTRAN, ejecucion.ESTADOS_DECISION),
            *_reglas(
                sustentacion.SUBPROCESO,
                sustentacion.REGISTRAN,
                sustentacion.ESTADOS_DECISION,
                frozenset({sustentacion.APROBACION}),
            ),
            *_reglas(titulo.SUBPROCESO, titulo.REGISTRAN, titulo.ESTADOS_DECISION),
            *_reglas_cambio(),
        ),
        tipos_notificacion=TIPOS_NOTIFICACION,
        requisitos_por_validar=POR_VALIDAR,
        efectos=(
            EfectoInscrito(proyecto.SUBPROCESO, "ENVIAR", CambiarEstadoGeneral(p.EN_PROYECTO)),
            EfectoInscrito(
                proyecto.SUBPROCESO,
                "INSCRIBIR",
                InscribirProyecto(ejecucion.SUBPROCESO, p.EN_EJECUCION),
            ),
            EfectoInscrito(
                ejecucion.SUBPROCESO,
                "APROBAR",
                PasarAFase(sustentacion.SUBPROCESO, p.EN_SUSTENTACION),
            ),
            EfectoInscrito(
                sustentacion.SUBPROCESO,
                "CONCLUIR",
                PasarAFase(titulo.SUBPROCESO, p.EN_TRAMITE_TITULO, por_integrante=True),
            ),
            EfectoInscrito(titulo.SUBPROCESO, "CONFERIR", ConcluirSiTerminanLosTramites()),
            EfectoInscrito(titulo.SUBPROCESO, "DENEGAR", ConcluirSiTerminanLosTramites()),
        ),
    )


def inscribir(registro: RegistroProcedimientos = REGISTRO) -> None:
    registro.inscribir_definicion(definicion_titulacion())
    registro.inscribir_manejador(p.PROCEDIMIENTO, proyecto.NOMINACION, ManejadorNominacion())
    registro.inscribir_manejador(
        p.PROCEDIMIENTO, sustentacion.APROBACION, ManejadorAprobacionSustentacion()
    )
    registro.inscribir_manejador(p.PROCEDIMIENTO, RESOLUCION_CAMBIO, ManejadorResolucionCambio())
    registro.inscribir_participantes(p.PROCEDIMIENTO, ParticipantesTitulacion())
    for trabajo, codigo in gestion.g.DOCUMENTO_DEL_TRABAJO.items():
        registro.inscribir_verificador(codigo, gestion.VerificadorOriginalidad(trabajo))
    for codigo, concepto in CONCEPTO_RECIBO.items():
        registro.inscribir_verificador(codigo, VerificadorReciboTitulacion(concepto))
