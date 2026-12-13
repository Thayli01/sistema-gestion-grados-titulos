"""Adaptadores del ORM para los puertos de `expedientes` (T043; research R19; data-model §3).

- "Obtener para modificar": `SELECT … FOR UPDATE` (solo la fila propia), siempre `Expediente`
  antes que `Subproceso`, con `lock_timeout` local a la transacción (`DB_LOCK_TIMEOUT`, 5 s por
  defecto). Superarlo se traduce en `ExpedienteOcupado` (409 `EXPEDIENTE_OCUPADO`).
- `GeneradorCodigoOrm`: `INSERT … ON CONFLICT DO NOTHING` de la fila del año, `SELECT … FOR
  UPDATE` e incremento, en la transacción de creación; el año lo da el `Reloj` (America/Lima).
- Las restricciones de la base son la última barrera: una violación de unicidad de `Decision`
  o `RecepcionFisica` se traduce en `DECISION_DUPLICADA` o `RECEPCION_DUPLICADA`.
- Nada se borra: los documentos se reemplazan con `reemplazado_por`.
"""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, OperationalError, connection, transaction
from django.db.models import (
    BooleanField,
    Case,
    DateTimeField,
    F,
    Max,
    Q,
    QuerySet,
    UUIDField,
    Value,
    When,
)

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.catalogos.infraestructura.invalidacion import obtener_servicio
from modulos.compartido.aplicacion.puertos import Reloj
from modulos.compartido.dominio.errores import Conflicto, ExpedienteOcupado
from modulos.expedientes.aplicacion.puertos import (
    MAQUINA_DEL_EXPEDIENTE,
    AmbitoConsulta,
    CriterioPendiente,
    DocumentoDatos,
    EtapaDatos,
    ExpedienteDatos,
    FilaBandeja,
    FiltroBandeja,
    IntegranteDatos,
    NuevaEtapa,
    NuevoDocumento,
    ObservacionDatos,
    RecepcionDatos,
    RegistroVisible,
    SubprocesoDatos,
)
from modulos.expedientes.dominio.etapa import CERRADAS
from modulos.identidad.infraestructura.modelos import Usuario
from modulos.plazos.dominio.calendario import CalendarioHabil

from .modelos import (
    ContadorExpediente,
    Decision,
    Documento,
    Etapa,
    Expediente,
    IntegranteExpediente,
    Observacion,
    RecepcionFisica,
    Subproceso,
)

ZONA_LIMA = ZoneInfo("America/Lima")
BLOQUEO_NO_DISPONIBLE = "55P03"  # lock_not_available
PREFIJOS = {"BACHILLER": "BAC", "TITULACION_TESIS": "TIT"}


# --- Transacción y bloqueo -----------------------------------------------------------------------


class UnidadTrabajoDjango:
    def transaccion(self) -> AbstractContextManager[None]:
        return transaction.atomic()


def _fijar_espera_de_bloqueo() -> None:
    if not connection.in_atomic_block:
        raise RuntimeError("El bloqueo de un expediente exige una transacción.")
    with connection.cursor() as cursor:
        # Solo para esta transacción (is_local = true): no afecta a otras de la conexión.
        cursor.execute(
            "SELECT set_config('lock_timeout', %s, true)", [f"{int(settings.DB_LOCK_TIMEOUT)}s"]
        )


def _bloquear(consulta: QuerySet[Any], pk: UUID) -> bool:
    _fijar_espera_de_bloqueo()
    try:
        return consulta.select_for_update(of=("self",)).filter(pk=pk).exists()
    except OperationalError as error:
        if getattr(error.__cause__, "sqlstate", None) == BLOQUEO_NO_DISPONIBLE:
            raise ExpedienteOcupado(
                "Otra acción está modificando este expediente. Intente nuevamente.",
                codigo="EXPEDIENTE_OCUPADO",
            ) from error
        raise


# --- Conversión a datos de la aplicación ---------------------------------------------------------


def _integrantes(expediente: Expediente) -> tuple[IntegranteDatos, ...]:
    return tuple(
        IntegranteDatos(i.id, i.estudiante_id, i.orden, i.estudiante.codigo)
        for i in expediente.integrantes.all()
    )


def _expediente(e: Expediente) -> ExpedienteDatos:
    return ExpedienteDatos(
        id=e.id, codigo=e.codigo, procedimiento=e.procedimiento, escuela_id=e.escuela_id,
        facultad_id=e.escuela.facultad_id, escuela=e.escuela.nombre, estado=e.estado,
        subproceso_actual=e.subproceso_actual, etapa_actual_id=e.etapa_actual_id,
        parametros_congelados=e.parametros_congelados, creado_en=e.creado_en,
        cerrado_en=e.cerrado_en, integrantes=_integrantes(e),
    )


def _subproceso(s: Subproceso) -> SubprocesoDatos:
    return SubprocesoDatos(
        id=s.id, expediente_id=s.expediente_id, tipo=s.tipo, integrante_id=s.integrante_id,
        integrante_usuario_id=s.integrante.estudiante_id if s.integrante else None,
        estado=s.estado, etapa_actual_id=s.etapa_actual_id, iniciado_en=s.iniciado_en,
        concluido_en=s.concluido_en,
    )


def _etapa(e: Etapa) -> EtapaDatos:
    return EtapaDatos(
        id=e.id, expediente_id=e.expediente_id, subproceso_id=e.subproceso_id, codigo=e.codigo,
        nombre=e.nombre, rol_responsable=e.rol_responsable, responsable_id=e.responsable_id,
        estado=e.estado, inicio=e.inicio, vence=e.vence, completada_en=e.completada_en,
    )


def _documento(d: Documento) -> DocumentoDatos:
    return DocumentoDatos(
        id=d.id, expediente_id=d.expediente_id, subproceso_id=d.subproceso_id, clase=d.clase,
        tipo_requisito_id=d.tipo_requisito_id,
        tipo_requisito=d.tipo_requisito.codigo if d.tipo_requisito else None,
        archivo=d.archivo, nombre_archivo=d.nombre_archivo, tipo_contenido=d.tipo_contenido,
        sha256=d.sha256, numero=d.numero, fecha_emision=d.fecha_emision, datos=d.datos,
        verificacion_externa=d.verificacion_externa, subido_por_id=d.subido_por_id,
        subido_en=d.subido_en, reemplazado_por_id=d.reemplazado_por_id,
    )


def _observacion(o: Observacion) -> ObservacionDatos:
    return ObservacionDatos(
        id=o.id, etapa_id=o.etapa_id, expediente_id=o.etapa.expediente_id,
        subproceso_id=o.etapa.subproceso_id, etapa_codigo=o.etapa.codigo, ronda=o.ronda,
        autor_id=o.autor_id, texto=o.texto, estado=o.estado,
        plazo_levantamiento=o.plazo_levantamiento, levantada_en=o.levantada_en,
    )


def _recepcion(r: RecepcionFisica) -> RecepcionDatos:
    return RecepcionDatos(
        id=r.id, expediente_id=r.expediente_id, subproceso_id=r.subproceso_id, tramite=r.tramite,
        numero_expediente_oficial=r.numero_expediente_oficial, anio=r.anio,
        fecha_oficial=r.fecha_oficial, constancia_id=r.constancia_id,
        registrado_por_id=r.registrado_por_id,
    )


def _expedientes() -> QuerySet[Expediente]:
    return Expediente.objects.select_related("escuela").prefetch_related(
        "integrantes__estudiante"
    )


def _subprocesos() -> QuerySet[Subproceso]:
    return Subproceso.objects.select_related("integrante").order_by("iniciado_en", "id")


def _vencida(ahora: datetime) -> Case:
    """La condición de `esta_vencida` en SQL, sobre `etapa_actual`: `vence < ahora` y la etapa
    no está COMPLETADA ni ANULADA; sin etapa o sin `vence`, no está vencida."""
    return Case(
        When(
            Q(etapa_actual__vence__lt=ahora)
            & ~Q(etapa_actual__estado__in=[c.value for c in CERRADAS]),
            then=Value(True),
        ),
        default=Value(False),
        output_field=BooleanField(),
    )


# --- Repositorio ---------------------------------------------------------------------------------


class RepositorioExpedientesOrm:
    # Expedientes
    def obtener(self, expediente_id: UUID) -> ExpedienteDatos | None:
        expediente = _expedientes().filter(pk=expediente_id).first()
        return _expediente(expediente) if expediente else None

    def obtener_para_modificar(self, expediente_id: UUID) -> ExpedienteDatos | None:
        if not _bloquear(Expediente.objects.all(), expediente_id):
            return None
        return self.obtener(expediente_id)  # lectura posterior al bloqueo: estado actualizado

    def crear_expediente(
        self, *, codigo: str, procedimiento: str, escuela_id: int, estado: str,
        parametros_congelados: Mapping[str, Any], estudiantes: Sequence[UUID],
        creado_en: datetime,
    ) -> UUID:
        expediente = Expediente.objects.create(
            codigo=codigo, procedimiento=procedimiento, escuela_id=escuela_id, estado=estado,
            parametros_congelados=dict(parametros_congelados), creado_en=creado_en,
        )
        IntegranteExpediente.objects.bulk_create(
            IntegranteExpediente(expediente=expediente, estudiante_id=usuario, orden=n)
            for n, usuario in enumerate(estudiantes, start=1)
        )
        return expediente.id

    def guardar_expediente(self, expediente_id: UUID, **campos: Any) -> None:
        Expediente.objects.filter(pk=expediente_id).update(**campos)

    # Subprocesos
    def subprocesos(self, expediente_id: UUID) -> list[SubprocesoDatos]:
        return [_subproceso(s) for s in _subprocesos().filter(expediente_id=expediente_id)]

    def subproceso_para_modificar(self, subproceso_id: UUID) -> SubprocesoDatos:
        _bloquear(Subproceso.objects.all(), subproceso_id)
        return _subproceso(_subprocesos().get(pk=subproceso_id))

    def crear_subproceso(
        self, *, expediente_id: UUID, tipo: str, integrante_id: UUID | None, estado: str,
        iniciado_en: datetime,
    ) -> UUID:
        return Subproceso.objects.create(
            expediente_id=expediente_id, tipo=tipo, integrante_id=integrante_id, estado=estado,
            iniciado_en=iniciado_en,
        ).id

    def guardar_subproceso(self, subproceso_id: UUID, **campos: Any) -> None:
        Subproceso.objects.filter(pk=subproceso_id).update(**campos)

    # Etapas
    def etapa(self, etapa_id: UUID) -> EtapaDatos | None:
        etapa = Etapa.objects.filter(pk=etapa_id).first()
        return _etapa(etapa) if etapa else None

    def etapas(self, expediente_id: UUID) -> list[EtapaDatos]:
        return [_etapa(e) for e in Etapa.objects.filter(expediente_id=expediente_id)
                .order_by("creada_en", "id")]

    def crear_etapa(self, nueva: NuevaEtapa) -> UUID:
        return Etapa.objects.create(
            expediente_id=nueva.expediente_id, subproceso_id=nueva.subproceso_id,
            codigo=nueva.codigo, nombre=nueva.nombre, rol_responsable=nueva.rol_responsable,
            responsable_id=nueva.responsable_id, estado=nueva.estado, inicio=nueva.inicio,
            vence=nueva.vence,
        ).id

    def actualizar_etapa(self, etapa_id: UUID, **campos: Any) -> None:
        Etapa.objects.filter(pk=etapa_id).update(**campos)

    # Documentos
    def documento(self, documento_id: UUID) -> DocumentoDatos | None:
        documento = Documento.objects.select_related("tipo_requisito").filter(
            pk=documento_id
        ).first()
        return _documento(documento) if documento else None

    def documentos(self, expediente_id: UUID) -> list[DocumentoDatos]:
        return [
            _documento(d) for d in Documento.objects.select_related("tipo_requisito")
            .filter(expediente_id=expediente_id).order_by("subido_en", "id")
        ]

    def requisito_vigente(
        self, expediente_id: UUID, subproceso_id: UUID | None, tipo_requisito_id: int
    ) -> DocumentoDatos | None:
        documento = Documento.objects.select_related("tipo_requisito").filter(
            expediente_id=expediente_id, subproceso_id=subproceso_id, clase="REQUISITO",
            tipo_requisito_id=tipo_requisito_id, reemplazado_por__isnull=True,
        ).first()
        return _documento(documento) if documento else None

    def crear_documento(self, nuevo: NuevoDocumento, reemplaza_a: UUID | None = None) -> UUID:
        nuevo_id = uuid4()
        if reemplaza_a is not None:
            # La FK es diferible (Django la crea DEFERRABLE INITIALLY DEFERRED): la versión
            # anterior deja de ser vigente antes de insertar la nueva, así el índice único
            # parcial nunca ve dos versiones vigentes.
            Documento.objects.filter(pk=reemplaza_a, reemplazado_por__isnull=True).update(
                reemplazado_por_id=nuevo_id
            )
        Documento.objects.create(
            id=nuevo_id, expediente_id=nuevo.expediente_id, subproceso_id=nuevo.subproceso_id,
            clase=nuevo.clase, tipo_requisito_id=nuevo.tipo_requisito_id, archivo=nuevo.archivo,
            nombre_archivo=nuevo.nombre_archivo, tipo_contenido=nuevo.tipo_contenido,
            sha256=nuevo.sha256, numero=nuevo.numero, fecha_emision=nuevo.fecha_emision,
            datos=dict(nuevo.datos) if nuevo.datos is not None else None,
            verificacion_externa=nuevo.verificacion_externa, subido_por_id=nuevo.subido_por_id,
        )
        return nuevo_id

    def actualizar_verificacion(self, documento_id: UUID, estado: str) -> None:
        Documento.objects.filter(pk=documento_id).update(verificacion_externa=estado)

    # Observaciones
    def observacion(self, observacion_id: UUID) -> ObservacionDatos | None:
        observacion = Observacion.objects.select_related("etapa").filter(
            pk=observacion_id
        ).first()
        return _observacion(observacion) if observacion else None

    def observaciones(self, expediente_id: UUID) -> list[ObservacionDatos]:
        return [
            _observacion(o) for o in Observacion.objects.select_related("etapa")
            .filter(etapa__expediente_id=expediente_id).order_by("creada_en", "id")
        ]

    def rondas(self, etapa_id: UUID) -> int:
        maximo = Observacion.objects.filter(etapa_id=etapa_id).aggregate(m=Max("ronda"))["m"]
        return int(maximo or 0)

    def pendientes_en_etapa(self, etapa_id: UUID) -> int:
        return Observacion.objects.filter(etapa_id=etapa_id, estado="PENDIENTE").count()

    def crear_observaciones(
        self, *, etapa_id: UUID, ronda: int, autor_id: UUID, textos: Sequence[str],
        plazo_levantamiento: datetime | None, creada_en: datetime,
    ) -> list[UUID]:
        creadas = [
            Observacion.objects.create(
                etapa_id=etapa_id, ronda=ronda, autor_id=autor_id, texto=texto,
                plazo_levantamiento=plazo_levantamiento, creada_en=creada_en,
            )
            for texto in textos
        ]
        return [o.id for o in creadas]

    def levantar_observacion(
        self, observacion_id: UUID, *, en: datetime, comentario: str,
        documento_id: UUID | None,
    ) -> None:
        Observacion.objects.filter(pk=observacion_id, estado="PENDIENTE").update(
            estado="LEVANTADA", levantada_en=en, comentario_levantamiento=comentario,
            documento_levantamiento_id=documento_id,
        )

    # Decisiones y recepciones
    def crear_decision(
        self, *, expediente_id: UUID, etapa_id: UUID, tipo: str, resultado: str,
        documento_id: UUID, registrada_por_id: UUID, rol_activo: str, registrada_en: datetime,
    ) -> UUID:
        try:
            with transaction.atomic():
                return Decision.objects.create(
                    expediente_id=expediente_id, etapa_id=etapa_id, tipo=tipo,
                    resultado=resultado, documento_id=documento_id,
                    registrada_por_id=registrada_por_id, rol_activo=rol_activo,
                    registrada_en=registrada_en,
                ).id
        except IntegrityError as error:
            raise Conflicto(
                "Esta decisión ya está registrada para la etapa.", codigo="DECISION_DUPLICADA"
            ) from error

    def crear_recepcion(
        self, *, expediente_id: UUID, subproceso_id: UUID | None, tramite: str, numero: str,
        fecha_oficial: datetime, constancia_id: UUID, registrado_por_id: UUID,
        registrada_en: datetime,
    ) -> UUID:
        try:
            with transaction.atomic():
                return RecepcionFisica.objects.create(
                    expediente_id=expediente_id, subproceso_id=subproceso_id, tramite=tramite,
                    numero_expediente_oficial=numero, fecha_oficial=fecha_oficial,
                    constancia_id=constancia_id, registrado_por_id=registrado_por_id,
                    registrada_en=registrada_en,
                ).id
        except IntegrityError as error:
            raise Conflicto(
                "Ya existe una recepción con ese número oficial en el mismo año.",
                codigo="RECEPCION_DUPLICADA",
            ) from error

    def recepciones(self, expediente_id: UUID) -> list[RecepcionDatos]:
        return [_recepcion(r) for r in RecepcionFisica.objects.filter(
            expediente_id=expediente_id
        ).order_by("fecha_oficial", "registrada_en")]

    def ultima_recepcion(
        self, expediente_id: UUID, subproceso_id: UUID | None
    ) -> RecepcionDatos | None:
        recepcion = RecepcionFisica.objects.filter(
            expediente_id=expediente_id, subproceso_id=subproceso_id
        ).order_by("-registrada_en", "-fecha_oficial").first()
        return _recepcion(recepcion) if recepcion else None

    # Consultas
    def _en_ambito(self, ambito: AmbitoConsulta) -> QuerySet[Expediente]:
        consulta = _expedientes()
        if ambito.institucional:
            return consulta
        if ambito.facultad_id is not None:
            return consulta.filter(escuela__facultad_id=ambito.facultad_id)
        if ambito.escuela_id is not None:
            return consulta.filter(escuela_id=ambito.escuela_id)
        if ambito.integrante_usuario_id is not None:
            return consulta.filter(
                integrantes__estudiante_id=ambito.integrante_usuario_id
            ).distinct()
        return consulta.filter(id__in=ambito.expediente_ids or ())

    def _filas(
        self, expediente: Expediente, subprocesos: list[Subproceso], ambito: AmbitoConsulta,
        etapas: dict[UUID, EtapaDatos], numeros: dict[tuple[UUID, UUID | None], str],
    ) -> list[FilaBandeja]:
        datos = _expediente(expediente)
        abiertos = [
            s for s in subprocesos
            if s.concluido_en is None and (
                ambito.integrante_usuario_id is None or s.integrante is None
                or s.integrante.estudiante_id == ambito.integrante_usuario_id
            )
        ]

        def etapa(etapa_id: UUID | None) -> EtapaDatos | None:
            return etapas.get(etapa_id) if etapa_id is not None else None

        if abiertos:  # una fila por subproceso abierto, con su etapa y vencimiento
            return [
                FilaBandeja(
                    datos, _subproceso(s), etapa(s.etapa_actual_id),
                    numeros.get((expediente.id, s.id)),
                )
                for s in abiertos
            ]
        return [
            FilaBandeja(
                datos, None, etapa(expediente.etapa_actual_id),
                numeros.get((expediente.id, None)),
            )
        ]

    def _construir(
        self, expedientes: list[Expediente], ambito: AmbitoConsulta
    ) -> list[FilaBandeja]:
        ids = [e.id for e in expedientes]
        subprocesos: dict[UUID, list[Subproceso]] = {}
        for s in _subprocesos().filter(expediente_id__in=ids):
            subprocesos.setdefault(s.expediente_id, []).append(s)
        etapas = {
            e.id: _etapa(e) for e in Etapa.objects.filter(expediente_id__in=ids).exclude(
                estado__in=("COMPLETADA", "ANULADA")
            )
        }
        numeros: dict[tuple[UUID, UUID | None], str] = {}
        for r in RecepcionFisica.objects.filter(expediente_id__in=ids).order_by("registrada_en"):
            numeros[(r.expediente_id, r.subproceso_id)] = r.numero_expediente_oficial
        filas: list[FilaBandeja] = []
        for expediente in expedientes:
            filas += self._filas(
                expediente, subprocesos.get(expediente.id, []), ambito, etapas, numeros
            )
        return filas

    def bandeja(
        self, ambito: AmbitoConsulta, filtro: FiltroBandeja, ahora: datetime
    ) -> tuple[int, list[FilaBandeja]]:
        """Filtros, orden y página en PostgreSQL; solo se cargan las filas de la página.

        Una fila por subproceso abierto visible (con su estado y su etapa) y una por expediente
        sin subprocesos abiertos visibles (con los del expediente): `UNION ALL` de las dos
        consultas, ordenado por expediente más reciente y, dentro de él, por inicio del
        subproceso. El total suma las dos partes, que no se solapan."""
        expedientes = Expediente.objects.filter(id__in=self._en_ambito(ambito).values("id"))
        if filtro.procedimiento:
            expedientes = expedientes.filter(procedimiento=filtro.procedimiento)
        if filtro.buscar:
            texto = filtro.buscar.strip()
            expedientes = expedientes.filter(id__in=Expediente.objects.filter(
                Q(codigo__icontains=texto)
                | Q(recepciones__numero_expediente_oficial__icontains=texto)
                | Q(integrantes__estudiante__usuario__nombres__icontains=texto)
                | Q(integrantes__estudiante__usuario__apellido_paterno__icontains=texto)
            ).values("id"))
        abiertos = Subproceso.objects.filter(
            expediente_id__in=expedientes.values("id"), concluido_en__isnull=True
        )
        if ambito.integrante_usuario_id is not None:  # el estudiante solo ve los suyos
            abiertos = abiertos.filter(
                Q(integrante__isnull=True)
                | Q(integrante__estudiante_id=ambito.integrante_usuario_id)
            )
        por_subproceso = abiertos
        sin_subproceso = expedientes.exclude(id__in=abiertos.values("expediente_id"))
        if filtro.subproceso:
            por_subproceso = por_subproceso.filter(tipo=filtro.subproceso)
            sin_subproceso = sin_subproceso.none()
        if filtro.estado:
            por_subproceso = por_subproceso.filter(estado=filtro.estado)
            sin_subproceso = sin_subproceso.filter(estado=filtro.estado)
        if filtro.vencidos is not None:
            por_subproceso = por_subproceso.annotate(vencida=_vencida(ahora)).filter(
                vencida=filtro.vencidos
            )
            sin_subproceso = sin_subproceso.annotate(vencida=_vencida(ahora)).filter(
                vencida=filtro.vencidos
            )
        total = por_subproceso.count() + sin_subproceso.count()
        columnas = ("e_id", "s_id", "creado", "orden")
        filas_subproceso = por_subproceso.order_by().annotate(
            e_id=F("expediente_id"), s_id=F("id"), creado=F("expediente__creado_en"),
            orden=F("iniciado_en"),
        ).values_list(*columnas)
        filas_expediente = sin_subproceso.order_by().annotate(
            e_id=F("id"), s_id=Value(None, output_field=UUIDField()), creado=F("creado_en"),
            orden=Value(None, output_field=DateTimeField()),
        ).values_list(*columnas)
        inicio = (max(filtro.pagina, 1) - 1) * filtro.por_pagina
        pagina = list(
            filas_subproceso.union(filas_expediente, all=True)
            .order_by("-creado", "e_id", "orden", "s_id")[inicio:inicio + filtro.por_pagina]
        )
        return total, self._filas_de_pagina([(e, s) for e, s, _, _ in pagina])

    def _filas_de_pagina(self, claves: list[tuple[UUID, UUID | None]]) -> list[FilaBandeja]:
        expediente_ids = {e for e, _ in claves}
        expedientes = {e.id: e for e in _expedientes().filter(id__in=expediente_ids)}
        subprocesos = {
            s.id: s for s in _subprocesos().filter(id__in={s for _, s in claves if s})
        }

        def etapa_actual_id(e: UUID, s: UUID | None) -> UUID | None:
            return (subprocesos[s] if s else expedientes[e]).etapa_actual_id

        etapas = {
            e.id: _etapa(e) for e in Etapa.objects.filter(
                id__in={etapa_actual_id(e, s) for e, s in claves} - {None}
            ).exclude(estado__in=[c.value for c in CERRADAS])
        }
        numeros: dict[tuple[UUID, UUID | None], str] = {}
        for r in RecepcionFisica.objects.filter(expediente_id__in=expediente_ids).order_by(
            "registrada_en"
        ):
            numeros[(r.expediente_id, r.subproceso_id)] = r.numero_expediente_oficial
        filas: list[FilaBandeja] = []
        for e, s in claves:
            etapa_id = etapa_actual_id(e, s)
            filas.append(FilaBandeja(
                _expediente(expedientes[e]), _subproceso(subprocesos[s]) if s else None,
                etapas.get(etapa_id) if etapa_id else None, numeros.get((e, s)),
            ))
        return filas

    def pendientes_recepcion(
        self, ambito: AmbitoConsulta, criterios: Sequence[CriterioPendiente]
    ) -> list[FilaBandeja]:
        filas: list[FilaBandeja] = []
        for criterio in criterios:
            consulta = self._en_ambito(ambito).filter(procedimiento=criterio.procedimiento)
            if criterio.maquina == MAQUINA_DEL_EXPEDIENTE:
                filas += [
                    f for f in self._construir(
                        list(consulta.filter(estado__in=criterio.estados)), ambito
                    )
                    if f.subproceso is None
                ]
            else:
                ids = Subproceso.objects.filter(
                    expediente__in=consulta, tipo=criterio.maquina,
                    estado__in=criterio.estados, concluido_en__isnull=True,
                ).values_list("id", flat=True)
                pendientes = set(ids)
                filas += [
                    f for f in self._construir(
                        list(consulta.filter(subprocesos__id__in=pendientes).distinct()), ambito
                    )
                    if f.subproceso is not None and f.subproceso.id in pendientes
                ]
        return filas


# --- Generador de códigos ------------------------------------------------------------------------


class GeneradorCodigoOrm:
    def __init__(self, reloj: Reloj) -> None:
        self._reloj = reloj

    def generar(self, procedimiento: str) -> str:
        if not connection.in_atomic_block:
            raise RuntimeError("El código se genera en la transacción que crea el expediente.")
        anio = self._reloj.ahora().astimezone(ZONA_LIMA).year
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO expedientes_contador (procedimiento, anio, ultimo) "
                "VALUES (%s, %s, 0) ON CONFLICT (procedimiento, anio) DO NOTHING",
                [procedimiento, anio],
            )
        contador = ContadorExpediente.objects.select_for_update().get(
            procedimiento=procedimiento, anio=anio
        )
        contador.ultimo += 1
        contador.save(update_fields=["ultimo"])
        return f"{PREFIJOS[procedimiento]}-{anio}-{contador.ultimo:06d}"


# --- Catálogos, calendario, historial y usuarios -------------------------------------------------


class LectorParametrosCatalogos:
    def requisitos(self, procedimiento: str, escuela_id: int) -> list[dict[str, Any]]:
        return obtener_servicio().requisitos(procedimiento, escuela_id)

    def plazo(self, codigo: str, escuela_id: int) -> dict[str, Any] | None:
        return obtener_servicio().parametro_plazo(codigo, escuela_id)


class CalendarioCatalogos:
    def calendario(self) -> CalendarioHabil:
        return CalendarioHabil(obtener_servicio().dias_no_laborables())


class LectorHistorialPostgres:
    def registros(self, expediente_id: UUID) -> list[RegistroVisible]:
        return [
            RegistroVisible(
                id=r.id, fecha_hora=r.fecha_hora, usuario_id=r.usuario_id,
                rol_activo=r.rol_activo, accion=r.accion, entidad=r.entidad,
                entidad_id=r.entidad_id, resumen=r.resumen,
            )
            for r in RegistroAuditoria.objects.filter(expediente_id=expediente_id)
            .order_by("fecha_hora", "id")
        ]


class DirectorioUsuariosOrm:
    def nombres(self, usuario_ids: Sequence[UUID]) -> dict[UUID, str]:
        return {
            u.id: u.get_full_name()
            for u in Usuario.objects.filter(pk__in=set(usuario_ids))
        }
