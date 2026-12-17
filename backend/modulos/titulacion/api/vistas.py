"""Vistas de titulación por tesis (T108; contracts/api-sistema.yaml, etiqueta Titulación).

Solo traducen HTTP a casos de uso. Las acciones genéricas (documentos, envío, transiciones,
observaciones y decisiones) usan las rutas de /expedientes.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.compartido.aplicacion.puertos import EventoAuditoria
from modulos.compartido.dominio.errores import (
    AccesoDenegado,
    NoEncontrado,
    ReglaNegocioViolada,
    ServicioExternoNoDisponible,
)
from modulos.compartido.infraestructura.fecha_fijada import obtener_reloj
from modulos.expedientes.api.serializadores import documento
from modulos.expedientes.api.vistas import actor, detalle, respuestas
from modulos.expedientes.aplicacion.casos_uso import (
    AbrirSubproceso,
    AdjuntarDocumento,
    AplicarTransicionDelProcedimiento,
    CrearExpediente,
    RegistrarDecision,
)
from modulos.expedientes.aplicacion.puertos import Actor
from modulos.expedientes.infraestructura.composicion import caso
from modulos.expedientes.infraestructura.repositorios import (
    CalendarioCatalogos,
    RepositorioExpedientesOrm,
)
from modulos.identidad.dominio.permisos import Accion, puede
from modulos.identidad.infraestructura.modelos import Docente, Estudiante
from modulos.integraciones.infraestructura.academico import RegistroAcademicoHttp
from modulos.integraciones.infraestructura.docentes import PersonalDocenteHttp

from ..aplicacion import casos_uso as cu
from ..aplicacion import gestion as g
from ..infraestructura import gestion
from ..infraestructura.repositorio import RepositorioTitulacionOrm
from ..proyecto.dominio.maquina import NOMINACION
from ..proyecto.dominio.reglas import puede_ser_asesor
from ..proyecto.infraestructura.modelos import Jurado, ProyectoTesis
from ..sustentacion.dominio import calificacion as cal


def _repo() -> RepositorioTitulacionOrm:
    return RepositorioTitulacionOrm()


def _auditar(a: Actor, accion: str, expediente_id: UUID, resumen: Mapping[str, Any]) -> None:
    AuditorPostgres().registrar(
        EventoAuditoria(
            accion=accion,
            entidad="Expediente",
            entidad_id=str(expediente_id),
            rol_activo=a.rol,
            usuario_id=a.usuario_id,
            expediente_id=expediente_id,
            resumen=dict(resumen),
        )
    )


def _aplicar(
    a: Actor, expediente_id: UUID, accion: str, subproceso_id: UUID, resumen: Mapping[str, Any]
) -> None:
    caso(AplicarTransicionDelProcedimiento).ejecutar(
        a, expediente_id, accion, subproceso_id, resumen
    )


def _sumar_dias_habiles(desde: datetime, dias: int) -> datetime:
    return CalendarioCatalogos().calendario().vencimiento(desde, dias, "DIAS_HABILES").fecha_hora


def _caso_sustentacion[C: cu.CasoSustentacion](clase: type[C]) -> C:
    # Reloj fijable solo con ENTORNO=desarrollo (fijar_fecha); en otro entorno, la hora real.
    return clase(_repo(), obtener_reloj().ahora, _auditar, _aplicar, _sumar_dias_habiles)


def _exigir_consulta(request: Request, expediente_id: UUID) -> None:
    ambito = _repo().ambito(expediente_id)
    if ambito is None:
        raise NoEncontrado("El expediente no existe.")
    if not puede(request.asignacion_activa, Accion.CONSULTAR_EXPEDIENTE, ambito):  # type: ignore[attr-defined]
        raise AccesoDenegado("No tiene acceso a este expediente.")


def _sustentacion(
    s: cu.SustentacionDatos, usuario_id: UUID, avisos: list[str] | None = None
) -> dict[str, Any]:
    miembros = _repo().miembros_vigentes(s.expediente_id)
    notas = _repo().calificaciones(s.id)
    cerrada = s.nota_final is not None
    return {
        "id": str(s.id),
        "intento": s.intento,
        "fecha_hora": s.fecha_hora.isoformat(),
        "lugar": s.lugar,
        "preside_id": str(s.preside_id),
        "publicada_en": s.publicada_en.isoformat() if s.publicada_en else None,
        "estado": s.estado,
        "nota_final": s.nota_final,
        "resultado": s.resultado or None,
        "con_observaciones": s.con_observaciones,
        # Con el reloj del servidor: la interfaz no decide con la hora del navegador.
        "calificacion_habilitada": s.estado == "PROGRAMADA"
        and cal.calificacion_habilitada(s.fecha_hora, obtener_reloj().ahora()),
        "calificaciones": [
            {
                "miembro_id": str(m.id),
                "docente_id": str(m.docente_id),
                "nombre": m.nombre,
                "cargo": m.cargo,
                "registrada": m.id in notas,
                # La nota individual solo la ve su autor hasta el cierre.
                "nota": notas.get(m.id) if cerrada or m.docente_id == usuario_id else None,
            }
            for m in miembros
        ],
        "advertencias": avisos or [],
    }


class FechaSerializer(serializers.Serializer[Any]):
    fecha_hora = serializers.DateTimeField()
    lugar = serializers.CharField(max_length=200)
    preside_id = serializers.UUIDField()


class ExpedientesTitulacionVista(APIView):
    accion = Accion.CREAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(201, 400, 403, 409, 503))
    def post(self, request: Request) -> Response:
        d = request.data
        try:
            asesor_id = UUID(str(d.get("asesor_id", "")))
        except ValueError:
            asesor_id = UUID(int=0)
        datos = cu.NuevoProyecto(
            titulo=str(d.get("titulo", "")),
            linea_investigacion=str(d.get("linea_investigacion", "")),
            enfoque=str(d.get("enfoque", "")),
            asesor_id=asesor_id,
            segundo_integrante_codigo=str(d.get("segundo_integrante_codigo") or ""),
            coasesor=d.get("coasesor") if isinstance(d.get("coasesor"), dict) else None,
        )
        creado = cu.IniciarTitulacion(
            _repo(),
            RegistroAcademicoHttp(),
            PersonalDocenteHttp(),
            caso(CrearExpediente).ejecutar,
            lambda a, e, t: caso(AbrirSubproceso).ejecutar(a, e, t),
            _adjuntar_dato,
        ).ejecutar(actor(request), datos)
        return detalle(request, creado.id, status.HTTP_201_CREATED)


class DocentesVista(APIView):
    """Docentes de la facultad con su verificación en el servicio de personal docente (para
    proponer asesor y nominar el jurado). Aditiva al contrato."""

    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], responses=respuestas(200, 403))
    def get(self, request: Request) -> Response:
        asignacion = request.asignacion_activa  # type: ignore[attr-defined]
        facultad = asignacion.facultad_id
        if facultad is None and asignacion.escuela_id is not None:
            from modulos.catalogos.infraestructura.modelos import EscuelaProfesional

            facultad = EscuelaProfesional.objects.get(pk=asignacion.escuela_id).facultad_id
        if facultad is None:
            estudiante = (
                Estudiante.objects.select_related("escuela")
                .filter(usuario_id=request.user.pk)
                .first()
            )
            facultad = estudiante.escuela.facultad_id if estudiante else None
        personal = PersonalDocenteHttp()
        resultado = []
        for docente in (
            Docente.objects.select_related("usuario")
            .filter(facultad_id=facultad, usuario__activo=True)
            .order_by("usuario__apellido_paterno")
        ):
            cuenta = cu.CuentaDocente(
                docente.usuario_id, docente.usuario.dni, docente.usuario.get_full_name()
            )
            fila: dict[str, Any] = {
                "id": str(cuenta.usuario_id),
                "nombre": cuenta.nombre,
                "verificacion": None,
                "puede_ser_asesor": None,
            }
            try:
                verificado = cu.verificar_docente(personal, cuenta)
                fila["verificacion"] = verificado.constancia()
                fila["puede_ser_asesor"] = puede_ser_asesor(verificado)
            except ServicioExternoNoDisponible:
                pass
            except Exception:  # noqa: BLE001 - docente sin ficha en el servicio
                fila["puede_ser_asesor"] = False
            resultado.append(fila)
        return Response(resultado)


class ProyectoVista(APIView):
    """Datos del proyecto, del jurado y de las sustentaciones (aditiva al contrato)."""

    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], responses=respuestas(200, 403, 404))
    def get(self, request: Request, id: UUID) -> Response:
        _exigir_consulta(request, id)
        proyecto = (
            ProyectoTesis.objects.select_related("asesor__usuario").filter(expediente_id=id).first()
        )
        if proyecto is None:
            raise NoEncontrado("El expediente no tiene proyecto de tesis.")
        return Response(
            {
                "titulo": proyecto.titulo,
                "linea_investigacion": proyecto.linea_investigacion,
                "enfoque": proyecto.enfoque,
                "asesor_id": str(proyecto.asesor_id),
                "asesor": proyecto.asesor.usuario.get_full_name(),
                "verificacion_docente": proyecto.verificacion_docente,
                "verificacion_bachiller": proyecto.verificacion_bachiller,
                "inscrito_en": proyecto.inscrito_en.isoformat() if proyecto.inscrito_en else None,
                "url_repositorio": proyecto.url_repositorio or None,
                # Porcentaje y constancia del servicio, sin calificar (spec, aspecto 19).
                "originalidad": proyecto.resultado_originalidad or {},
                # Para registrar el retiro de un integrante (Art. 23).
                "integrantes": [
                    {
                        "id": str(i.id),
                        "codigo": i.estudiante.codigo,
                        "nombre": i.estudiante.usuario.get_full_name(),
                    }
                    for i in proyecto.expediente.integrantes.select_related("estudiante__usuario")
                ],
                "jurado": _jurado(id),
                "sustentaciones": [
                    _sustentacion(s, request.user.pk) for s in _repo().sustentaciones(id)
                ],
            }
        )


def _jurado(expediente_id: UUID) -> dict[str, Any] | None:
    jurado = Jurado.objects.filter(expediente_id=expediente_id).first()
    if jurado is None:
        return None
    return {
        "nominado_en": jurado.nominado_en.isoformat(),
        "acto_nominacion_id": str(jurado.acto_nominacion_id),
        "miembros": [
            {
                "id": str(m.id),
                "docente_id": str(m.docente_id),
                "nombre": m.nombre,
                "cargo": m.cargo,
                "es_asesor": m.es_asesor,
                "verificacion": m.verificacion,
            }
            for m in _repo().miembros_vigentes(expediente_id)
        ],
    }


class JuradoVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], responses=respuestas(200, 403, 404, 503))
    def get(self, request: Request, id: UUID) -> Response:
        _exigir_consulta(request, id)
        candidatos = [
            UUID(c) for c in request.query_params.get("miembros", "").split(",") if c.strip()
        ]
        sugerido = cu.SugerirPresidente(_repo(), PersonalDocenteHttp()).ejecutar(candidatos)
        return Response(
            {
                "jurado": _jurado(id),
                "presidente_sugerido_id": str(sugerido) if sugerido else None,
            }
        )

    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(200, 400, 403, 409))
    def put(self, request: Request, id: UUID) -> Response:
        d = request.data
        caso(RegistrarDecision).ejecutar(
            actor(request),
            id,
            NOMINACION,
            "FAVORABLE",
            UUID(str(d.get("acto_nominacion_id"))),
            None,
            {
                "miembros": [str(m) for m in d.get("miembros") or []],
                "presidente_id": str(d.get("presidente_id", "")),
                "justificacion_contratados": str(d.get("justificacion_contratados") or ""),
            },
        )
        return Response({"jurado": _jurado(id)})


class SustentacionesVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], responses=respuestas(200, 403, 404))
    def get(self, request: Request, id: UUID) -> Response:
        _exigir_consulta(request, id)
        return Response([_sustentacion(s, request.user.pk) for s in _repo().sustentaciones(id)])

    @extend_schema(
        tags=["Titulación"], request=FechaSerializer, responses=respuestas(201, 400, 403, 409)
    )
    def post(self, request: Request, id: UUID) -> Response:
        datos = FechaSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        v = datos.validated_data
        r = _caso_sustentacion(cu.ProgramarSustentacion).ejecutar(
            actor(request), id, v["fecha_hora"], v["lugar"], v["preside_id"]
        )
        return Response(
            _sustentacion(r.sustentacion, request.user.pk, r.advertencias),
            status=status.HTTP_201_CREATED,
        )


class PublicarVista(APIView):
    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(200, 403, 409))
    def post(self, request: Request, id: UUID) -> Response:
        r = _caso_sustentacion(cu.PublicarSustentacion).ejecutar(actor(request), id)
        return Response(_sustentacion(r.sustentacion, request.user.pk, r.advertencias))


class SuspenderVista(APIView):
    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(200, 400, 403, 409))
    def post(self, request: Request, id: UUID) -> Response:
        campo = serializers.DateTimeField()
        nueva = campo.to_internal_value(request.data.get("nueva_fecha_hora", ""))
        r = _caso_sustentacion(cu.SuspenderSustentacion).ejecutar(
            actor(request), id, str(request.data.get("motivo", "")), nueva
        )
        return Response(_sustentacion(r.sustentacion, request.user.pk, r.advertencias))


class CalificacionesVista(APIView):
    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(200, 400, 403, 409))
    def put(self, request: Request, id: UUID) -> Response:
        try:
            nota = int(request.data.get("nota"))
        except (TypeError, ValueError):
            nota = -1
        r = _caso_sustentacion(cu.CalificarSustentacion).ejecutar(actor(request), id, nota)
        return Response(_sustentacion(r.sustentacion, request.user.pk))


class CerrarVista(APIView):
    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(200, 403, 409))
    def post(self, request: Request, id: UUID) -> Response:
        r = _caso_sustentacion(cu.CerrarCalificacion).ejecutar(
            actor(request), id, bool(request.data.get("con_observaciones", False))
        )
        return Response(_sustentacion(r.sustentacion, request.user.pk))


def _adjuntar_dato(
    a: Actor, expediente_id: UUID, subproceso_id: UUID, codigo: str, datos: Mapping[str, Any]
) -> None:
    caso(AdjuntarDocumento).ejecutar(
        a,
        expediente_id,
        "REQUISITO",
        archivo=None,
        subproceso_id=subproceso_id,
        tipo_requisito=codigo,
        datos=datos,
    )


class TramiteTituloVista(APIView):
    accion = Accion.ENVIAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(200, 403, 409, 503))
    def post(self, request: Request, id: UUID) -> Response:
        cu.IniciarTramiteTitulo(
            _repo(), RegistroAcademicoHttp(), _adjuntar_dato, obtener_reloj().ahora
        ).ejecutar(actor(request), id)
        return detalle(request, id)


# --- Solicitudes de cambio, retiros y originalidad (FR-015, FR-022; Art. 18, 21, 23, 33) -------


def _solicitud(s: g.SolicitudDatos) -> dict[str, Any]:
    return {
        "id": str(s.id),
        "tipo": s.tipo,
        "miembro_id": str(s.miembro_id) if s.miembro_id else None,
        "miembro": s.miembro_nombre or None,
        "solicitante": s.solicitante_nombre,
        "rol_solicitante": s.rol_solicitante,
        "justificacion": s.justificacion,
        "estado": s.estado,
        "creada_en": s.creada_en.isoformat(),
        "resolucion_id": str(s.resolucion_id) if s.resolucion_id else None,
        "reemplazo": s.reemplazo_nombre or None,
        "resuelta_en": s.resuelta_en.isoformat() if s.resuelta_en else None,
    }


def _retiro(r: g.RetiroDatos) -> dict[str, Any]:
    return {
        "id": str(r.id),
        "integrante_id": str(r.integrante_id),
        "integrante": r.integrante_nombre,
        "motivo": r.motivo,
        "sustento_id": str(r.sustento_id) if r.sustento_id else None,
        "registrado_en": r.registrado_en.isoformat(),
        "rol_activo": r.rol_activo,
        "estado": r.estado,
        "resolucion": (
            {
                "id": str(r.resolucion_id),
                "numero": r.resolucion_numero,
                "fecha_emision": r.resolucion_fecha.isoformat() if r.resolucion_fecha else None,
            }
            if r.resolucion_id
            else None
        ),
    }


def _uuid_opcional(valor: object, campo: str) -> UUID | None:
    if valor in (None, ""):
        return None
    try:
        return UUID(str(valor))
    except ValueError:
        raise ReglaNegocioViolada(
            "Identificador no válido.", codigo="DATOS_INVALIDOS", campos={campo: ["No válido."]}
        ) from None


class SolicitudesCambioVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], responses=respuestas(200, 403, 404))
    def get(self, request: Request, id: UUID) -> Response:
        _exigir_consulta(request, id)
        return Response([_solicitud(s) for s in gestion.repo().solicitudes(id)])

    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(201, 400, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        d = request.data
        solicitud = gestion.solicitar_cambio().ejecutar(
            actor(request),
            id,
            str(d.get("tipo", "")),
            _uuid_opcional(d.get("miembro_id"), "miembro_id"),
            str(d.get("justificacion", "")),
        )
        return Response(_solicitud(solicitud), status=status.HTTP_201_CREATED)


class OriginalidadVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(201, 400, 403, 404))
    def post(self, request: Request, id: UUID) -> Response:
        d = request.data
        documento_id = _uuid_opcional(d.get("documento_id"), "documento_id") or UUID(int=0)
        gestion.registrar_originalidad().ejecutar(
            actor(request), id, str(d.get("trabajo", "")), documento_id
        )
        datos = RepositorioExpedientesOrm().documento(documento_id)
        assert datos is not None
        return Response(documento(datos), status=status.HTTP_201_CREATED)


class RetirosVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], responses=respuestas(200, 403, 404))
    def get(self, request: Request, id: UUID) -> Response:
        _exigir_consulta(request, id)
        return Response([_retiro(r) for r in gestion.repo().retiros(id)])

    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(201, 400, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        d = request.data
        archivo = request.FILES.get("archivo")
        retiro = gestion.registrar_retiro().ejecutar(
            actor(request),
            id,
            _uuid_opcional(d.get("integrante_id"), "integrante_id") or UUID(int=0),
            str(d.get("motivo", "")),
            _uuid_opcional(d.get("documento_id"), "documento_id"),
            (archivo, archivo.name or "sustento") if archivo else None,
        )
        return Response(_retiro(retiro), status=status.HTTP_201_CREATED)


class ResolucionRetiroVista(APIView):
    accion = Accion.CONSULTAR_EXPEDIENTE

    @extend_schema(tags=["Titulación"], request=None, responses=respuestas(200, 400, 403, 404, 409))
    def post(self, request: Request, id: UUID) -> Response:
        retiro = gestion.registrar_resolucion_retiro().ejecutar(
            actor(request),
            id,
            _uuid_opcional(request.data.get("documento_id"), "documento_id") or UUID(int=0),
        )
        return Response(_retiro(retiro))
