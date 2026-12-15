"""Solicitudes de cambio, retiro de integrante y originalidad por la API (T092, T093, T094, T098
en lo que cubre; FR-015, FR-022; Art. 18, 21, 23, 30, 33).

Comprueba, contra PostgreSQL y con el procedimiento real inscrito:
- que una solicitud de cambio no cambia nada hasta registrar la decisión RESOLUCION_CAMBIO con
  su acto resolutivo, y que el jurado resultante sigue cumpliendo los Art. 16 y 20;
- que el retiro de un integrante y su resolución no modifican integrantes ni estados;
- que la originalidad guarda el porcentaje y la constancia sin calificarlos, y que con el
  servicio caído el documento queda NO_DISPONIBLE y se completa con el reintento genérico;
- permisos por rol, auditoría y notificaciones.
"""

import io
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from rest_framework.test import APIClient

from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.catalogos.infraestructura.modelos import EscuelaProfesional
from modulos.compartido.dominio.errores import ServicioExternoNoDisponible
from modulos.expedientes.infraestructura.modelos import (
    Documento,
    Expediente,
    IntegranteExpediente,
    Subproceso,
)
from modulos.identidad.infraestructura.modelos import AsignacionRol, Docente, Rol, Usuario
from modulos.integraciones.aplicacion.puertos import (
    AnalisisOriginalidad,
    SituacionDocente,
    VerificacionRecibo,
)
from modulos.notificaciones.infraestructura.modelos import Notificacion
from modulos.titulacion.infraestructura.modelos import RetiroIntegrante, SolicitudCambio
from modulos.titulacion.proyecto.infraestructura.modelos import MiembroJurado, ProyectoTesis
from tests.integration.titulacion.test_recorrido_titulacion import (
    CLAVE,
    DOCENTES,
    RegistroFalso,
    cliente,
    p,  # noqa: F401 - fixture compartida
    pdf,
)

pytestmark = pytest.mark.django_db
LIMA = ZoneInfo("America/Lima")
EXTRA = {"asesor2": ("60000020", "NOMBRADO", "ASOCIADO", 8),
         "jurado3": ("60000021", "NOMBRADO", "ASOCIADO", 6)}


class PersonalFalso:
    def situacion(self, dni: str) -> SituacionDocente | None:
        for d, condicion, categoria, anios in (*DOCENTES.values(), *EXTRA.values()):
            if d == dni:
                return SituacionDocente(dni, condicion, categoria, anios, True)
        return None


class PagosFalso:
    def verificar_recibo(self, numero: str, concepto: str, dni: str) -> VerificacionRecibo:
        return VerificacionRecibo(numero, True, concepto, 80.0, None, None)


class OriginalidadFalsa:
    caido = False

    def analizar(self, contenido: bytes, nombre: str, tipo_trabajo: str) -> AnalisisOriginalidad:
        if OriginalidadFalsa.caido:
            raise ServicioExternoNoDisponible("no disponible")
        return AnalisisOriginalidad("ORI-FICTICIO", 12.5, "https://ejemplo.invalid/ORI-FICTICIO")


@pytest.fixture(autouse=True)
def entorno(settings: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    settings.DOCUMENTOS_DIR = str(tmp_path)
    settings.STORAGE_BACKEND = "local"
    for ruta in (
        "modulos.titulacion.api.vistas",
        "modulos.titulacion.infraestructura.registro",
        "modulos.titulacion.infraestructura.gestion",
    ):
        monkeypatch.setattr(f"{ruta}.PersonalDocenteHttp", PersonalFalso)
    monkeypatch.setattr("modulos.titulacion.api.vistas.RegistroAcademicoHttp", RegistroFalso)
    monkeypatch.setattr("modulos.titulacion.infraestructura.verificadores.PagosHttp", PagosFalso)
    monkeypatch.setattr(
        "modulos.titulacion.infraestructura.gestion.OriginalidadHttp", OriginalidadFalsa
    )
    OriginalidadFalsa.caido = False


@pytest.fixture
def q(p: dict[str, Usuario]) -> dict[str, Usuario]:  # noqa: F811
    """Personas de la prueba del recorrido, más dos docentes y el Director de Escuela."""
    facultad = Docente.objects.get(usuario=p["asesor"]).facultad
    escuela = EscuelaProfesional.objects.get(codigo="EPT")
    personas = dict(p)
    for nombre, (dni, *_resto) in EXTRA.items():
        u = Usuario.objects.create_user(
            dni=dni, correo=f"{nombre}@ejemplo.test", password=CLAVE, nombres=nombre.title(),
            apellido_paterno="Ficticio", apellido_materno="Prueba",
        )
        AsignacionRol.objects.create(usuario=u, rol=Rol.ASESOR)
        AsignacionRol.objects.create(usuario=u, rol=Rol.JURADO)
        Docente.objects.create(usuario=u, facultad=facultad)
        personas[nombre] = u
    director = Usuario.objects.create_user(
        dni="50000019", correo="director@ejemplo.test", password=CLAVE, nombres="Director",
        apellido_paterno="Ficticio", apellido_materno="Prueba",
    )
    AsignacionRol.objects.create(usuario=director, rol=Rol.DIRECTOR_ESCUELA, escuela=escuela)
    personas["director"] = director
    return personas


class Expedi:
    """Expediente de dos tesistas llevado por la API hasta PROYECTO_EN_REVISION con jurado."""

    def __init__(self, q: dict[str, Usuario]) -> None:
        self.q = q
        self.t1 = cliente(q["tesista1"])
        self.decano = cliente(q["decano"])
        creado = self.t1.post("/api/v1/titulacion/expedientes", {
            "titulo": "Tesis ficticia", "linea_investigacion": "Sistemas",
            "enfoque": "MIXTO", "asesor_id": str(q["asesor"].pk),
            "segundo_integrante_codigo": "T-0002",
        }, format="json")
        assert creado.status_code == 201, creado.content
        self.id = creado.json()["id"]
        self.base = f"/api/v1/expedientes/{self.id}"
        self.tit = f"/api/v1/titulacion/{self.id}"
        for r in self.t1.get(self.base).json()["requisitos"]:
            if r["cumplido"]:
                continue
            datos: dict[str, Any] = {"clase": "REQUISITO", "tipo_requisito": r["codigo"],
                                     "archivo": pdf(f"{r['codigo']}.pdf")}
            if r["tipo_dato"] == "VERIFICACION_EXTERNA":
                datos["datos"] = '{"numero_recibo": "REC-1"}'
            assert self.t1.post(f"{self.base}/documentos", datos,
                                format="multipart").status_code == 201
        assert self.t1.post(f"{self.base}/enviar", {}, format="json").status_code == 200
        r = cliente(q["mesa"]).post("/api/v1/mesa-partes/recepciones", {
            "expediente_id": self.id, "numero_expediente_oficial": "EXP-900",
            "fecha_oficial": datetime(2026, 12, 10, 9, tzinfo=LIMA).isoformat(),
            "constancia": pdf("constancia.pdf"),
        }, format="multipart")
        assert r.status_code == 201, r.content
        nominado = self.decano.put(f"{self.tit}/jurado", {
            "miembros": [str(q["asesor"].pk), str(q["jurado1"].pk), str(q["jurado2"].pk)],
            "presidente_id": str(q["jurado1"].pk),
            "acto_nominacion_id": self.emitido(self.decano, "NOM-1"),
        }, format="json")
        assert nominado.status_code == 200, nominado.content

    def emitido(self, c: APIClient, numero: str) -> str:
        r = c.post(f"{self.base}/documentos", {
            "clase": "RESOLUCION", "numero": numero, "fecha_emision": "2026-12-12",
            "archivo": pdf(f"{numero}.pdf"),
        }, format="multipart")
        assert r.status_code == 201, r.content
        return str(r.json()["id"])

    def resolver(self, c: APIClient, solicitud: str, resultado: str, numero: str,
                 **extra: Any) -> Any:
        return c.post(f"{self.base}/decisiones", {
            "tipo": "RESOLUCION_CAMBIO", "resultado": resultado,
            "documento_id": self.emitido(c, numero), "solicitud_cambio_id": solicitud, **extra,
        }, format="json")

    def jurado(self) -> set[str]:
        return {m["docente_id"] for m in self.t1.get(f"{self.tit}/proyecto").json()["jurado"]
                ["miembros"]}

    def estados(self) -> list[tuple[str, str]]:
        return sorted(Subproceso.objects.filter(expediente_id=self.id)
                      .values_list("tipo", "estado"))


def notificados(tipo: str) -> set[Any]:
    return set(Notificacion.objects.filter(tipo=tipo).values_list("destinatario_id", flat=True))


def test_cambio_de_miembro_del_jurado_solo_con_el_acto_resolutivo(q: dict[str, Usuario]) -> None:
    e = Expedi(q)
    t1, asesor = e.t1, cliente(q["asesor"], Rol.ASESOR)
    miembros = e.t1.get(f"{e.tit}/proyecto").json()["jurado"]["miembros"]
    j2 = next(m["id"] for m in miembros if m["docente_id"] == str(q["jurado2"].pk))
    del_asesor = next(m["id"] for m in miembros if m["es_asesor"])
    url = f"{e.tit}/solicitudes-cambio"

    corta = t1.post(url, {"tipo": "MIEMBRO_JURADO", "miembro_id": j2, "justificacion": "corta"},
                    format="json")
    assert corta.status_code == 400
    al_asesor = t1.post(url, {"tipo": "MIEMBRO_JURADO", "miembro_id": del_asesor,
                              "justificacion": "Problemas de comunicación con el jurado."},
                        format="json")
    assert al_asesor.status_code == 400
    # El asesor solo puede pedir el cambio de asesor (Art. 33), no el de un jurado (Art. 18).
    assert asesor.post(url, {"tipo": "MIEMBRO_JURADO", "miembro_id": j2,
                             "justificacion": "Problemas de comunicación con el jurado."},
                       format="json").status_code == 403
    antes = e.estados()
    hecha = t1.post(url, {"tipo": "MIEMBRO_JURADO", "miembro_id": j2,
                          "justificacion": "Incomprensiones reiteradas con el miembro revisor."},
                    format="json")
    assert hecha.status_code == 201, hecha.content
    solicitud = hecha.json()
    assert solicitud["estado"] == "PENDIENTE"
    duplicada = t1.post(url, {"tipo": "MIEMBRO_JURADO", "miembro_id": j2,
                              "justificacion": "Incomprensiones reiteradas con el miembro."},
                        format="json")
    assert duplicada.status_code == 409
    assert duplicada.json()["codigo"] == "SOLICITUD_CAMBIO_DUPLICADA"
    # Registrada, no aplicada: el jurado y los estados siguen igual.
    assert str(q["jurado2"].pk) in e.jurado() and e.estados() == antes
    assert {q["decano"].pk, q["asesor"].pk, q["tesista2"].pk} <= notificados("SOLICITUD_CAMBIO")
    assert q["tesista1"].pk not in notificados("SOLICITUD_CAMBIO")  # quien actúa

    sin_solicitud = e.decano.post(f"{e.base}/decisiones", {
        "tipo": "RESOLUCION_CAMBIO", "resultado": "FAVORABLE",
        "documento_id": e.emitido(e.decano, "RC-0"),
    }, format="json")
    assert sin_solicitud.status_code == 400
    assert sin_solicitud.json()["codigo"] == "SOLICITUD_CAMBIO_REQUERIDA"
    # Art. 20: un contratado en el jurado exige justificación.
    contratado = e.resolver(e.decano, solicitud["id"], "FAVORABLE", "RC-1",
                            nuevo_docente_id=str(q["contratado"].pk))
    assert contratado.status_code == 400
    assert contratado.json()["codigo"] == "JUSTIFICACION_CONTRATADOS_REQUERIDA"
    # El estudiante no registra actos resolutivos.
    assert t1.post(f"{e.base}/decisiones", {
        "tipo": "RESOLUCION_CAMBIO", "resultado": "FAVORABLE",
        "documento_id": e.emitido(e.decano, "RC-2"), "solicitud_cambio_id": solicitud["id"],
        "nuevo_docente_id": str(q["jurado3"].pk),
    }, format="json").status_code == 403
    resuelta = e.resolver(e.decano, solicitud["id"], "FAVORABLE", "RC-3",
                          nuevo_docente_id=str(q["jurado3"].pk))
    assert resuelta.status_code == 201, resuelta.content

    assert e.jurado() == {str(q["asesor"].pk), str(q["jurado1"].pk), str(q["jurado3"].pk)}
    nuevo = MiembroJurado.objects.get(docente_id=q["jurado3"].pk, vigente=True)
    assert nuevo.reemplaza_a.docente_id == q["jurado2"].pk and nuevo.cargo == "MIEMBRO"
    fila = SolicitudCambio.objects.get(pk=solicitud["id"])
    assert fila.estado == "RESUELTA_FAVORABLE" and fila.decision_id and fila.resolucion_id
    assert e.estados() == antes  # RESOLUCION_CAMBIO no produce transición
    assert {q["jurado2"].pk, q["jurado3"].pk} <= notificados("SOLICITUD_CAMBIO")
    # El miembro reemplazado deja de tener acceso; el nuevo lo obtiene.
    assert cliente(q["jurado2"], Rol.JURADO).get(e.base).status_code in (403, 404)
    assert cliente(q["jurado3"], Rol.JURADO).get(e.base).status_code == 200
    otra = e.resolver(e.decano, solicitud["id"], "FAVORABLE", "RC-4",
                      nuevo_docente_id=str(q["asesor2"].pk))
    assert otra.status_code == 409 and otra.json()["codigo"] == "SOLICITUD_CAMBIO_RESUELTA"
    acciones = set(RegistroAuditoria.objects.filter(expediente_id=e.id)
                   .values_list("accion", flat=True))
    assert {"SOLICITUD_CAMBIO_REGISTRADA", "DECISION_REGISTRADA"} <= acciones
    historial = t1.get(f"{e.base}/historial").json()
    assert any("Solicitud de cambio registrada" in h["descripcion"] for h in historial)


def test_renuncia_y_cambio_de_asesor(q: dict[str, Usuario]) -> None:
    e = Expedi(q)
    asesor = cliente(q["asesor"], Rol.ASESOR)
    personal = cliente(q["personal"])
    url = f"{e.tit}/solicitudes-cambio"
    renuncia = asesor.post(url, {"tipo": "ASESOR",
                                 "justificacion": "Renuncio a la asesoría por carga académica."},
                           format="json")
    assert renuncia.status_code == 201, renuncia.content
    desfavorable = e.resolver(personal, renuncia.json()["id"], "DESFAVORABLE", "RA-1")
    assert desfavorable.status_code == 201, desfavorable.content
    assert ProyectoTesis.objects.get(expediente_id=e.id).asesor_id == q["asesor"].pk
    assert (SolicitudCambio.objects.get(pk=renuncia.json()["id"]).estado
            == "RESUELTA_DESFAVORABLE")

    pedida = e.t1.post(url, {"tipo": "ASESOR",
                             "justificacion": "El asesor renunció; proponemos otro docente."},
                       format="json")
    assert pedida.status_code == 201
    sin_perfil = e.resolver(e.decano, pedida.json()["id"], "FAVORABLE", "RA-2",
                            nuevo_docente_id=str(q["contratado"].pk))
    assert sin_perfil.status_code == 400
    assert sin_perfil.json()["codigo"] == "ASESOR_NO_CUMPLE_PERFIL"
    hecho = e.resolver(e.decano, pedida.json()["id"], "FAVORABLE", "RA-3",
                       nuevo_docente_id=str(q["asesor2"].pk))
    assert hecho.status_code == 201, hecho.content
    assert ProyectoTesis.objects.get(expediente_id=e.id).asesor_id == q["asesor2"].pk
    # El asesor integra el jurado (Art. 16): se reemplaza también allí.
    assert e.jurado() == {str(q["asesor2"].pk), str(q["jurado1"].pk), str(q["jurado2"].pk)}
    assert MiembroJurado.objects.get(docente_id=q["asesor2"].pk, vigente=True).es_asesor


def test_retiro_de_integrante_no_cambia_el_tramite(q: dict[str, Usuario]) -> None:
    e = Expedi(q)
    integrantes = list(IntegranteExpediente.objects.filter(expediente_id=e.id)
                       .values_list("id", "estudiante__usuario_id"))
    segundo = next(i for i, u in integrantes if u == q["tesista2"].pk)
    url = f"{e.tit}/retiros"
    antes = (e.estados(), Expediente.objects.get(pk=e.id).estado, sorted(integrantes))

    assert e.decano.post(url, {"integrante_id": str(segundo),
                               "motivo": "Cambio de situación del integrante."},
                         format="json").status_code == 403
    assert e.t1.post(url, {"integrante_id": str(segundo), "motivo": "corto"},
                     format="json").status_code == 400
    hecho = e.t1.post(url, {"integrante_id": str(segundo),
                            "motivo": "El segundo integrante se retira por motivos personales."},
                      format="json")
    assert hecho.status_code == 201, hecho.content
    assert hecho.json()["estado"] == "PENDIENTE_RESOLUCION"
    assert e.t1.post(url, {"integrante_id": str(segundo),
                           "motivo": "El segundo integrante se retira por motivos personales."},
                     format="json").json()["codigo"] == "RETIRO_YA_REGISTRADO"
    esperados = {"tesista2": q["tesista2"].pk, "asesor": q["asesor"].pk,
                 "director": q["director"].pk}
    recibidos = notificados("RETIRO_INTEGRANTE")
    assert {n for n, u in esperados.items() if u not in recibidos} == set()

    personal = cliente(q["personal"])
    reso = f"/api/v1/titulacion/retiros/{hecho.json()['id']}/resolucion"
    requisito = e.t1.get(e.base).json()["requisitos"][0]["documento"]["id"]
    assert personal.post(reso, {"documento_id": requisito},
                         format="json").json()["codigo"] == "DOCUMENTO_DECISION_INVALIDO"
    assert e.t1.post(reso, {"documento_id": e.emitido(personal, "RF-1")},
                     format="json").status_code == 403
    resuelto = personal.post(reso, {"documento_id": e.emitido(personal, "RF-2")}, format="json")
    assert resuelto.status_code == 200, resuelto.content
    assert resuelto.json()["estado"] == "RESOLUCION_REGISTRADA"
    assert resuelto.json()["resolucion"]["numero"] == "RF-2"
    assert personal.post(reso, {"documento_id": e.emitido(personal, "RF-3")},
                         format="json").json()["codigo"] == "RETIRO_YA_RESUELTO"
    # El sistema no decide la continuidad: integrantes, subprocesos y estados intactos.
    despues = (e.estados(), Expediente.objects.get(pk=e.id).estado, sorted(
        IntegranteExpediente.objects.filter(expediente_id=e.id)
        .values_list("id", "estudiante__usuario_id")))
    assert despues == antes
    assert RetiroIntegrante.objects.filter(expediente_id=e.id).count() == 1
    assert e.t1.get(url).json()[0]["estado"] == "RESOLUCION_REGISTRADA"


def test_originalidad_registra_porcentaje_sin_calificarlo(q: dict[str, Usuario]) -> None:
    e = Expedi(q)
    asesor = cliente(q["asesor"], Rol.ASESOR)
    requisitos = {r["codigo"]: r["documento"]["id"]
                  for r in e.t1.get(e.base).json()["requisitos"] if r["documento"]}
    url = f"{e.tit}/originalidad"
    cuerpo = {"trabajo": "PROYECTO_TESIS", "documento_id": requisitos["PROY_DOCUMENTO"]}

    assert e.t1.post(url, cuerpo, format="json").status_code == 403
    assert asesor.post(url, {**cuerpo, "documento_id": requisitos["PROY_SOLICITUD"]},
                       format="json").status_code == 400
    OriginalidadFalsa.caido = True
    pendiente = asesor.post(url, cuerpo, format="json")
    assert pendiente.status_code == 201, pendiente.content
    assert pendiente.json()["verificacion_externa"] == "NO_DISPONIBLE"
    assert e.t1.get(f"{e.tit}/proyecto").json()["originalidad"] == {}
    OriginalidadFalsa.caido = False
    # Reintento genérico del núcleo (verificador inscrito para el documento del proyecto).
    reintento = e.t1.post(f"/api/v1/documentos/{requisitos['PROY_DOCUMENTO']}"
                          "/reintentar-verificacion")
    assert reintento.status_code == 200, reintento.content
    assert reintento.json()["verificacion_externa"] == "VERIFICADO"
    resultado = e.t1.get(f"{e.tit}/proyecto").json()["originalidad"]["PROYECTO_TESIS"]
    assert resultado["porcentaje_similitud"] == 12.5
    assert resultado["constancia_url"].endswith("ORI-FICTICIO")
    assert asesor.post(url, cuerpo, format="json").status_code == 201
    assert q["tesista1"].pk in notificados("ORIGINALIDAD")
    assert RegistroAuditoria.objects.filter(
        expediente_id=e.id, accion="ORIGINALIDAD_REGISTRADA").count() == 2


def test_retiro_con_documento_de_sustento(q: dict[str, Usuario]) -> None:
    """El integrante adjunta el sustento al registrar el retiro (multipart): queda como documento
    SUSTENTO del expediente, descargable, con la validación de formato de todo documento."""
    e = Expedi(q)
    segundo = next(i["id"] for i in e.t1.get(f"{e.tit}/proyecto").json()["integrantes"]
                   if i["codigo"] == "T-0002")
    url = f"{e.tit}/retiros"
    texto = io.BytesIO(b"no es un pdf")
    texto.name = "sustento.txt"
    malo = e.t1.post(url, {"integrante_id": segundo, "motivo": "Retiro por motivos de salud.",
                           "archivo": texto}, format="multipart")
    assert malo.status_code == 400 and malo.json()["codigo"] == "ARCHIVO_FORMATO_NO_PERMITIDO"
    assert RetiroIntegrante.objects.count() == 0
    hecho = e.t1.post(url, {"integrante_id": segundo, "motivo": "Retiro por motivos de salud.",
                            "archivo": pdf("sustento.pdf")}, format="multipart")
    assert hecho.status_code == 201, hecho.content
    sustento = hecho.json()["sustento_id"]
    documento = Documento.objects.get(pk=sustento)
    assert documento.clase == "SUSTENTO" and documento.subido_por_id == q["tesista1"].pk
    assert e.t1.get(f"/api/v1/documentos/{sustento}/archivo").status_code == 200
    assert cliente(q["personal"]).get(f"/api/v1/documentos/{sustento}/archivo").status_code == 200
    # La carga genérica de documentos no admite la clase SUSTENTO.
    assert e.t1.post(f"{e.base}/documentos", {"clase": "SUSTENTO", "archivo": pdf("x.pdf")},
                     format="multipart").status_code == 400
