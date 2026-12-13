"""Recepción física por Mesa de Partes (T045; FR-006a, FR-006b; research R2, R5, R19).

- Solo el rol activo MESA_PARTES registra la recepción (acción exclusiva del mapa general y rol
  autorizado por la transición de recepción de la máquina).
- Número oficial único por año (en la base) y fecha oficial no futura, con su constancia.
- El trámite no lo envía Mesa de Partes: se obtiene de la definición del procedimiento según el
  estado "pendiente de recepción física" del expediente o del subproceso.
- La fecha oficial es el evento de inicio de la etapa siguiente cuando su regla de plazo lo
  declara así; nunca la fecha de la carga digital.
- El registro bloquea el expediente y el subproceso (research R19).
"""

from datetime import datetime
from uuid import UUID

from modulos.compartido.dominio.errores import AccesoDenegado, ReglaNegocioViolada
from modulos.expedientes.dominio.maquina_estados import TipoTransicion
from modulos.identidad.dominio.permisos import Accion, puede

from .casos_uso import ArchivoNuevo, CasoExpediente, ambito_de
from .puertos import Actor, FilaBandeja, NuevoDocumento


class ListarPendientesRecepcion(CasoExpediente):
    """Una fila por expediente o subproceso que espera recepción, en el ámbito del rol."""

    def ejecutar(self, actor: Actor) -> list[FilaBandeja]:
        if not puede(actor.asignacion, Accion.REGISTRAR_RECEPCION_FISICA):
            self._auditar(
                actor, "ACCESO_DENEGADO", None, {"accion_solicitada": "PENDIENTES_RECEPCION"}
            )
            raise AccesoDenegado("Solo Mesa de Partes consulta los pendientes de recepción.")
        return self.d.repositorio.pendientes_recepcion(
            ambito_de(actor, self.d.registro), self.d.registro.criterios_pendientes()
        )


class RegistrarRecepcionFisica(CasoExpediente):
    def ejecutar(
        self, actor: Actor, expediente_id: UUID, numero: str, fecha_oficial: datetime,
        constancia: ArchivoNuevo, subproceso_id: UUID | None = None,
    ) -> UUID:
        numero = numero.strip()
        if not numero:
            raise ReglaNegocioViolada(
                "Indique el número de expediente oficial.", codigo="DATOS_INVALIDOS",
                campos={"numero_expediente_oficial": ["Obligatorio."]},
            )
        if fecha_oficial.tzinfo is None:
            raise ReglaNegocioViolada(
                "La fecha oficial debe indicar su zona horaria.", codigo="DATOS_INVALIDOS",
                campos={"fecha_oficial": ["Fecha y hora con zona horaria."]},
            )

        def operar() -> UUID:
            ahora = self.d.reloj.ahora()
            if fecha_oficial > ahora:
                raise ReglaNegocioViolada(
                    "La fecha oficial no puede ser posterior al registro.",
                    codigo="FECHA_OFICIAL_FUTURA",
                    campos={"fecha_oficial": ["No puede ser futura."]},
                )
            expediente = self._obtener(expediente_id, bloquear=True)
            self._exigir(actor, Accion.REGISTRAR_RECEPCION_FISICA, expediente)
            subproceso = self._seleccionar(expediente, subproceso_id, actor, bloquear=True)
            objetivo = self._objetivo(expediente, subproceso)
            transicion = objetivo.maquina.transicion_de_tipo(
                objetivo.estado, TipoTransicion.RECEPCION
            )
            objetivo.maquina.autorizar(transicion, actor.rol)
            tramite = objetivo.maquina.tramite_pendiente(objetivo.estado)
            assert tramite is not None  # la máquina lo garantiza para la transición RECEPCION
            guardado = self.d.almacen.guardar(constancia.contenido, constancia.nombre)
            sub_id = subproceso.id if subproceso else None
            constancia_id = self.d.repositorio.crear_documento(
                NuevoDocumento(
                    expediente_id=expediente.id, subproceso_id=sub_id,
                    clase="CONSTANCIA_RECEPCION", tipo_requisito_id=None,
                    archivo=guardado.ruta, nombre_archivo=constancia.nombre,
                    tipo_contenido=guardado.tipo_contenido, sha256=guardado.sha256,
                    numero=numero, fecha_emision=None, datos=None, verificacion_externa="",
                    subido_por_id=actor.usuario_id,
                )
            )
            recepcion_id = self.d.repositorio.crear_recepcion(
                expediente_id=expediente.id, subproceso_id=sub_id, tramite=tramite,
                numero=numero, fecha_oficial=fecha_oficial, constancia_id=constancia_id,
                registrado_por_id=actor.usuario_id, registrada_en=ahora,
            )
            cambio = self._aplicar(actor, expediente, objetivo, transicion)
            self._auditar(
                actor, "RECEPCION_REGISTRADA", expediente.id,
                {
                    **cambio.resumen, "tramite": tramite, "documento_id": str(constancia_id),
                    "recepcion_id": str(recepcion_id),
                },
            )
            return recepcion_id

        return self._en_transaccion(actor, "REGISTRAR_RECEPCION_FISICA", expediente_id, operar)
