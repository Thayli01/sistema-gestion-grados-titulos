"""Recorrido completo de la titulación por tesis por la API (T097; US3, US5, US6).

Dos tesistas, de principio a fin, con el procedimiento real inscrito y los servicios externos
sustituidos por dobles: registro del proyecto (con los rechazos de asesor sin perfil y de
integrante sin bachiller), recepción física, nominación del jurado con sugerencia de presidente,
dos rondas de observaciones (la tercera se rechaza), dictamen e inscripción; presentación y
aprobación de la tesis; solicitud, programación, calificación (15, 16, 16 → 16, Art. 42–43) y
acto resolutivo con la URL del repositorio; trámite de título de cada integrante con requisitos
precargados hasta TITULO_CONFERIDO, y el expediente CONCLUIDO.

La titulación usa un reloj controlado (`RelojFijable`, el mismo mecanismo de `fijar_fecha`): el
jurado no califica ni cierra antes de la fecha programada (Art. 39–41, SUSTENTACION_NO_REALIZADA) y
sí después.
"""

import io
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from rest_framework.test import APIClient

from demo.datos_titulacion import crear_plazos_titulacion, crear_requisitos_titulacion
from modulos.auditoria.infraestructura.modelos import RegistroAuditoria
from modulos.catalogos.infraestructura.modelos import EscuelaProfesional, Facultad
from modulos.compartido.infraestructura.reloj import RelojFijable
from modulos.identidad.infraestructura.modelos import (
    AsignacionRol,
    Docente,
    Estudiante,
    Rol,
    Usuario,
)
from modulos.integraciones.aplicacion.puertos import (
    SituacionAcademica,
    SituacionDocente,
    VerificacionRecibo,
)
from modulos.titulacion.dominio.requisitos import PRECARGADOS, REQUISITOS

pytestmark = pytest.mark.django_db
CLAVE = "Clave-de-prueba-123"
LIMA = ZoneInfo("America/Lima")

DOCENTES = {
    "asesor": ("60000010", "NOMBRADO", "ASOCIADO", 10),
    "jurado1": ("60000011", "NOMBRADO", "PRINCIPAL", 20),
    "jurado2": ("60000012", "NOMBRADO", "AUXILIAR", 5),
    "contratado": ("60000013", "CONTRATADO", "AUXILIAR", 1),
}
CON_BACHILLER = {"T-0001", "T-0002"}
# Hora fijada para la titulación; None = hora real (la lee RelojFijable en cada consulta).
HORA_FIJADA: dict[str, datetime | None] = {"valor": None}


class RegistroFalso:
    def situacion(self, codigo: str) -> SituacionAcademica | None:
        return SituacionAcademica(
            codigo, "", "EPT", True, 200, 200, True, 2019, 2024, codigo in CON_BACHILLER, True,
            "ESCUELA", "Inglés",
        )


class PagosFalso:
    def verificar_recibo(self, numero: str, concepto: str, dni: str) -> VerificacionRecibo:
        return VerificacionRecibo(numero, numero.startswith("REC-"), concepto, 80.0, None, None)


class PersonalFalso:
    def situacion(self, dni: str) -> SituacionDocente | None:
        for d, condicion, categoria, anios in DOCENTES.values():
            if d == dni:
                return SituacionDocente(dni, condicion, categoria, anios, True)
        return None


@pytest.fixture(autouse=True)
def entorno(settings: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    settings.DOCUMENTOS_DIR = str(tmp_path)
    settings.STORAGE_BACKEND = "local"
    for ruta in ("modulos.titulacion.api.vistas", "modulos.titulacion.infraestructura.registro"):
        monkeypatch.setattr(f"{ruta}.PersonalDocenteHttp", PersonalFalso)
    monkeypatch.setattr("modulos.titulacion.api.vistas.RegistroAcademicoHttp", RegistroFalso)
    monkeypatch.setattr("modulos.titulacion.infraestructura.verificadores.PagosHttp", PagosFalso)
    HORA_FIJADA["valor"] = None
    monkeypatch.setattr(
        "modulos.titulacion.api.vistas.obtener_reloj",
        lambda: RelojFijable(lambda: HORA_FIJADA["valor"]),
    )


@pytest.fixture
def p(db: Any) -> dict[str, Usuario]:
    facultad = Facultad.objects.create(codigo="FT", nombre="Facultad Ficticia")
    escuela = EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EPT", nombre="Escuela Ficticia", permite_tesis_grupal=True
    )
    crear_requisitos_titulacion()
    crear_plazos_titulacion()
    datos: dict[str, tuple[str, list[dict[str, Any]]]] = {
        "tesista1": ("50000011", [{"rol": Rol.ESTUDIANTE, "escuela": escuela}]),
        "tesista2": ("50000012", [{"rol": Rol.ESTUDIANTE, "escuela": escuela}]),
        "sin_bachiller": ("50000013", [{"rol": Rol.ESTUDIANTE, "escuela": escuela}]),
        "mesa": ("50000014", [{"rol": Rol.MESA_PARTES, "facultad": facultad}]),
        "decano": ("50000015", [{"rol": Rol.DECANO, "facultad": facultad}]),
        "personal": ("50000016", [{"rol": Rol.PERSONAL_ADMINISTRATIVO, "facultad": facultad}]),
        "comision": ("50000017", [{"rol": Rol.COMISION_DICTAMINADORA, "facultad": facultad}]),
        "unidad": ("50000018", [{"rol": Rol.UNIDAD_CGT}]),
        **{
            nombre: (dni, [{"rol": Rol.ASESOR}, {"rol": Rol.JURADO}])
            for nombre, (dni, *_resto) in DOCENTES.items()
        },
    }
    personas = {}
    for nombre, (dni, asignaciones) in datos.items():
        usuario = Usuario.objects.create_user(
            dni=dni, correo=f"{nombre}@ejemplo.test", password=CLAVE, nombres=nombre.title(),
            apellido_paterno="Ficticio", apellido_materno="Prueba",
        )
        for asignacion in asignaciones:
            AsignacionRol.objects.create(usuario=usuario, **asignacion)
        personas[nombre] = usuario
    for i, nombre in enumerate(("tesista1", "tesista2", "sin_bachiller"), start=1):
        Estudiante.objects.create(usuario=personas[nombre], codigo=f"T-000{i}", escuela=escuela)
    for nombre in DOCENTES:
        Docente.objects.create(usuario=personas[nombre], facultad=facultad)
    return personas


def cliente(usuario: Usuario, rol: str | None = None) -> APIClient:
    c = APIClient()
    assert c.post("/api/v1/auth/login", {"usuario": usuario.dni, "clave": CLAVE},
                  format="json").status_code == 200
    if rol:
        asignacion = AsignacionRol.objects.get(usuario=usuario, rol=rol)
        r = c.put("/api/v1/auth/rol-activo", {"asignacion_id": str(asignacion.id)},
                   format="json")
        assert r.status_code == 200, r.content
    return c


def pdf(nombre: str) -> io.BytesIO:
    archivo = io.BytesIO(b"%PDF-1.4\n% ficticio\n")
    archivo.name = nombre
    return archivo


def test_recorrido_completo_de_la_titulacion(p: dict[str, Usuario]) -> None:
    t1, t2 = cliente(p["tesista1"]), cliente(p["tesista2"])
    asesor = str(p["asesor"].pk)
    proyecto = {"titulo": "Tesis ficticia", "linea_investigacion": "Sistemas",
                "enfoque": "CUANTITATIVO", "asesor_id": asesor,
                "segundo_integrante_codigo": "T-0002"}

    # Rechazos: asesor contratado con 1 año; integrante sin bachiller.
    r = t1.post("/api/v1/titulacion/expedientes",
                {**proyecto, "asesor_id": str(p["contratado"].pk)}, format="json")
    assert r.status_code == 400 and r.json()["codigo"] == "ASESOR_SIN_PERFIL"
    r = t1.post("/api/v1/titulacion/expedientes",
                {**proyecto, "segundo_integrante_codigo": "T-0003"}, format="json")
    assert r.status_code == 400 and r.json()["codigo"] == "GRADO_BACHILLER_REQUERIDO"

    creado = t1.post("/api/v1/titulacion/expedientes", proyecto, format="json")
    assert creado.status_code == 201, creado.content
    eid = creado.json()["id"]
    base = f"/api/v1/expedientes/{eid}"
    # Ambos integrantes ven el mismo expediente.
    assert t2.get(base).json()["id"] == eid
    assert t1.post("/api/v1/titulacion/expedientes", proyecto,
                   format="json").json()["codigo"] == "TITULACION_EN_CURSO"

    def subproceso(c: APIClient, tipo: str, codigo: str | None) -> str:
        for s in c.get(base).json()["subprocesos"]:
            if s["tipo"] == tipo and (codigo is None or s["integrante"] == codigo):
                return str(s["id"])
        raise AssertionError(tipo)

    def estado(tipo: str) -> str:
        return next(s["estado"] for s in t1.get(base).json()["subprocesos"] if s["tipo"] == tipo)

    def pendientes(c: APIClient, sub: str) -> list[dict[str, Any]]:
        return [r for r in c.get(base).json()["requisitos"]
                if r["subproceso_id"] == sub and not r["cumplido"]]

    def completar(c: APIClient, tipo: str, codigo: str | None = None) -> str:
        """Presenta los requisitos pendientes del subproceso según su tipo de dato."""
        sub = next(s["id"] for s in c.get(base).json()["subprocesos"]
                   if s["tipo"] == tipo and (codigo is None or s["integrante"] == codigo))
        for r in pendientes(c, sub):
            datos: dict[str, Any] = {"clase": "REQUISITO", "tipo_requisito": r["codigo"],
                                     "subproceso_id": sub}
            if r["tipo_dato"] == "DATO":
                datos["datos"] = '{"valor": "2024"}'
            else:
                datos["archivo"] = pdf(f"{r['codigo']}.pdf")
            if r["tipo_dato"] == "VERIFICACION_EXTERNA":
                datos["datos"] = '{"numero_recibo": "REC-DEMO-1"}'
            subido = c.post(f"{base}/documentos", datos, format="multipart")
            assert subido.status_code == 201, subido.content
            if r["tipo_dato"] == "VERIFICACION_EXTERNA":
                doc = subido.json()["id"]
                v = c.post(f"/api/v1/documentos/{doc}/reintentar-verificacion").json()
                assert v["verificacion_externa"] == "VERIFICADO", (r["codigo"], v)
        assert pendientes(c, sub) == []
        return str(sub)

    def enviar(c: APIClient, sub: str | None = None) -> None:
        r = c.post(f"{base}/enviar", {"subproceso_id": sub} if sub else {}, format="json")
        assert r.status_code == 200, r.content

    numero = iter(range(100, 200))

    def recibir(sub: str | None = None) -> None:
        datos = {"expediente_id": eid, "numero_expediente_oficial": f"EXP-{next(numero)}",
                 "fecha_oficial": datetime(2026, 12, 10, 9, tzinfo=LIMA).isoformat(),
                 "constancia": pdf("constancia.pdf")}
        if sub:
            datos["subproceso_id"] = sub
        r = cliente(p["mesa"]).post("/api/v1/mesa-partes/recepciones", datos, format="multipart")
        assert r.status_code == 201, r.content

    def emitido(c: APIClient, tipo: str, sub: str | None = None) -> str:
        datos: dict[str, Any] = {"clase": "ACTO_ADMINISTRATIVO", "numero": f"{tipo}-1",
                                 "fecha_emision": "2026-12-11", "archivo": pdf(f"{tipo}.pdf")}
        if sub:
            datos["subproceso_id"] = sub
        r = c.post(f"{base}/documentos", datos, format="multipart")
        assert r.status_code == 201, (tipo, r.content)
        return str(r.json()["id"])

    def decidir(c: APIClient, tipo: str, sub: str | None = None, **extra: Any) -> None:
        cuerpo = {"tipo": tipo, "resultado": "FAVORABLE", "documento_id": emitido(c, tipo, sub),
                  **extra}
        if sub:
            cuerpo["subproceso_id"] = sub
        r = c.post(f"{base}/decisiones", cuerpo, format="json")
        assert r.status_code == 201, (tipo, r.content)

    def transitar(c: APIClient, accion: str, sub: str | None = None) -> None:
        r = c.post(f"{base}/transiciones",
                   {"accion": accion, **({"subproceso_id": sub} if sub else {})}, format="json")
        assert r.status_code == 200, (accion, r.content)

    # --- PROYECTO ------------------------------------------------------------------------
    proyecto_sub = subproceso(t1, "PROYECTO", None)
    faltan = t1.post(f"{base}/enviar", {}, format="json")
    assert faltan.status_code == 400
    # Art. 15: solicitud, a) y c); b) (datos del asesor) quedó registrado con la propuesta.
    assert set(faltan.json()["campos"]) == {"PROY_SOLICITUD", "PROY_DOCUMENTO",
                                             "PROY_RECIBO_PAGO"}
    assert proyecto_sub == completar(t1, "PROYECTO")
    enviar(t1)
    assert t1.get(base).json()["estado"] == "EN_PROYECTO"
    recibir()
    assert estado("PROYECTO") == "PROYECTO_RECIBIDO"

    decano = cliente(p["decano"])
    miembros = [asesor, str(p["jurado1"].pk), str(p["jurado2"].pk)]
    sugerido = decano.get(f"/api/v1/titulacion/{eid}/jurado",
                          {"miembros": ",".join(miembros)}).json()
    assert sugerido["presidente_sugerido_id"] == str(p["jurado1"].pk)  # PRINCIPAL
    sin_asesor = decano.put(f"/api/v1/titulacion/{eid}/jurado", {
        "miembros": [str(p["jurado1"].pk), str(p["jurado2"].pk), str(p["contratado"].pk)],
        "presidente_id": str(p["jurado1"].pk), "acto_nominacion_id": emitido(decano, "NOM"),
    }, format="json")
    assert sin_asesor.status_code == 400
    assert sin_asesor.json()["codigo"] == "ASESOR_FUERA_DEL_JURADO"
    nominado = decano.put(f"/api/v1/titulacion/{eid}/jurado", {
        "miembros": miembros, "presidente_id": str(p["jurado1"].pk),
        "acto_nominacion_id": emitido(decano, "NOMINACION"),
    }, format="json")
    assert nominado.status_code == 200, nominado.content
    assert len(nominado.json()["jurado"]["miembros"]) == 3
    assert estado("PROYECTO") == "PROYECTO_EN_REVISION"

    presidente = cliente(p["jurado1"], Rol.JURADO)
    for ronda in (1, 2):
        r = presidente.post(f"{base}/observaciones",
                            {"observaciones": [f"Observación ronda {ronda}"]}, format="json")
        assert r.status_code == 201, r.content
        for o in t1.get(base).json()["observaciones_pendientes"]:
            assert t1.post(f"/api/v1/observaciones/{o['id']}/levantar",
                           {"comentario": "Levantada"}, format="json").status_code == 200
        transitar(t1, "LEVANTAR")
    tercera = presidente.post(f"{base}/observaciones", {"observaciones": ["Otra"]},
                              format="json")
    assert tercera.status_code == 409
    assert tercera.json()["codigo"] == "MAXIMO_RONDAS_OBSERVACION"
    decidir(presidente, "DICTAMEN_PROYECTO")
    decidir(cliente(p["personal"]), "INSCRIPCION_PROYECTO")
    assert t1.get(base).json()["estado"] == "EN_EJECUCION"
    assert estado("EJECUCION") == "EN_EJECUCION"

    # --- EJECUCION -----------------------------------------------------------------------
    completar(t1, "EJECUCION")
    enviar(t1)
    recibir()
    transitar(decano, "REMITIR_JURADO")
    decidir(presidente, "APROBACION_TESIS")
    assert t1.get(base).json()["estado"] == "EN_SUSTENTACION"

    # --- SUSTENTACION --------------------------------------------------------------------
    completar(t2, "SUSTENTACION")
    enviar(t2)
    recibir()
    fecha = (datetime.now(LIMA) + timedelta(days=20)).replace(microsecond=0)
    programada = decano.post(f"/api/v1/titulacion/{eid}/sustentaciones", {
        "fecha_hora": fecha.isoformat(), "lugar": "Auditorio ficticio",
        "preside_id": str(p["decano"].pk),
    }, format="json")
    assert programada.status_code == 201, programada.content
    sid = programada.json()["id"]
    assert estado("SUSTENTACION") == "SUSTENTACION_PROGRAMADA"
    assert programada.json()["calificacion_habilitada"] is False
    assert decano.post(f"/api/v1/titulacion/sustentaciones/{sid}/publicar").status_code == 200

    # Art. 39–41: antes de la fecha y hora programadas no se califica ni se cierra.
    antes = cliente(p["jurado2"], Rol.JURADO).put(
        f"/api/v1/titulacion/sustentaciones/{sid}/calificaciones", {"nota": 16}, format="json")
    assert antes.status_code == 409 and antes.json()["codigo"] == "SUSTENTACION_NO_REALIZADA"
    assert "hora de Lima" in antes.json()["mensaje"]
    cierre_antes = presidente.post(f"/api/v1/titulacion/sustentaciones/{sid}/cerrar", {},
                                   format="json")
    assert cierre_antes.status_code == 409
    assert cierre_antes.json()["codigo"] == "SUSTENTACION_NO_REALIZADA"
    HORA_FIJADA["valor"] = fecha - timedelta(minutes=1)
    un_minuto_antes = cliente(p["jurado2"], Rol.JURADO).put(
        f"/api/v1/titulacion/sustentaciones/{sid}/calificaciones", {"nota": 16}, format="json")
    assert un_minuto_antes.json()["codigo"] == "SUSTENTACION_NO_REALIZADA"

    # Concluido el acto (reloj controlado: dos horas después de la hora programada).
    HORA_FIJADA["valor"] = fecha + timedelta(hours=2)
    notas = {"asesor": 15, "jurado1": 16, "jurado2": 16}
    for nombre, nota in notas.items():
        r = cliente(p[nombre], Rol.JURADO).put(
            f"/api/v1/titulacion/sustentaciones/{sid}/calificaciones", {"nota": nota},
            format="json")
        assert r.status_code == 200, r.content
        assert r.json()["calificacion_habilitada"] is True
    no_presidente = cliente(p["jurado2"], Rol.JURADO).post(
        f"/api/v1/titulacion/sustentaciones/{sid}/cerrar", {}, format="json")
    assert no_presidente.status_code == 403
    cerrada = presidente.post(f"/api/v1/titulacion/sustentaciones/{sid}/cerrar", {},
                              format="json")
    assert cerrada.status_code == 200, cerrada.content
    assert (cerrada.json()["nota_final"], cerrada.json()["resultado"]) == (16, "APROBADO")
    assert cerrada.json()["calificacion_habilitada"] is False  # ya REALIZADA
    HORA_FIJADA["valor"] = None
    assert estado("SUSTENTACION") == "APROBADO"
    decidir(decano, "APROBACION_SUSTENTACION",
            url_repositorio="https://repositorio.ejemplo.test/tesis/1")
    assert t1.get(base).json()["estado"] == "EN_TRAMITE_TITULO"

    # --- TRAMITE_TITULO (uno por integrante) ---------------------------------------------
    for codigo, c in (("T-0001", t1), ("T-0002", t2)):
        sub = subproceso(c, "TRAMITE_TITULO", codigo)
        iniciado = c.post(f"/api/v1/titulacion/{eid}/tramite-titulo")
        assert iniciado.status_code == 200, iniciado.content
        presentes = {
            r["codigo"] for r in iniciado.json()["requisitos"]
            if r["subproceso_id"] == sub and r["cumplido"]
        }
        assert presentes == set(PRECARGADOS)
        # Art. 73 f) no se precarga y, como l), queda marcado como pendiente de validación.
        assert "TIT_RESOLUCION_SUSTENTACION" not in presentes
        por_validar = {
            r["codigo"] for r in iniciado.json()["requisitos"]
            if r["subproceso_id"] == sub and r["validacion_pendiente"]
        }
        assert por_validar == {"TIT_RESOLUCION_SUSTENTACION", "TIT_CONSTANCIA_ORIGINALIDAD"}
        falta = c.post(f"{base}/enviar", {"subproceso_id": sub}, format="json")
        # Art. 73 a)–n): el titulando presenta los que el sistema no conoce.
        assert falta.status_code == 400 and set(falta.json()["campos"]) == {
            r.codigo for r in REQUISITOS
            if r.subproceso == "TRAMITE_TITULO" and r.codigo not in PRECARGADOS
        }
        assert completar(c, "TRAMITE_TITULO", codigo) == sub
        enviar(c, sub)
        recibir(sub)
        transitar(decano, "DERIVAR_COMISION", sub)
        decidir(cliente(p["comision"]), "DICTAMEN_TITULO", sub)
        decidir(decano, "ACTO_FACULTAD_TITULO", sub)
        unidad = cliente(p["unidad"])
        decidir(unidad, "CONFORMIDAD_TITULO", sub)
        decidir(unidad, "ACUERDO_CU_TITULO", sub)

    final = decano.get(base).json()
    assert final["estado"] == "CONCLUIDO"
    assert {s["estado"] for s in final["subprocesos"] if s["tipo"] == "TRAMITE_TITULO"} == {
        "TITULO_CONFERIDO"}
    acciones = set(RegistroAuditoria.objects.filter(expediente_id=eid)
                   .values_list("accion", flat=True))
    assert {"EXPEDIENTE_CREADO", "SUBPROCESO_ABIERTO", "DECISION_REGISTRADA",
            "SUSTENTACION_PUBLICADA", "CALIFICACION_REGISTRADA",
            "ESTADO_GENERAL_CAMBIADO"} <= acciones

    # Notificaciones en el sistema (FR-024): cada uno ve las suyas en su bandeja.
    def avisos(c: APIClient) -> list[dict[str, Any]]:
        r = c.get("/api/v1/notificaciones")
        assert r.status_code == 200
        return [n for n in r.json() if n["expediente_id"] == eid]

    del_tesista = avisos(t1)
    assert {"ETAPA_ASIGNADA", "OBSERVACION", "DECISION"} <= {n["tipo"] for n in del_tesista}
    assert any("pasó a la etapa" in n["mensaje"] for n in del_tesista)
    # Responsables por rol en su ámbito: Mesa de Partes (recepción), Decano y Comisión.
    for persona in ("mesa", "decano", "comision"):
        assert any(n["tipo"] == "ETAPA_ASIGNADA" for n in avisos(cliente(p[persona]))), persona
    # Jurado designado: el miembro recibe la asignación de la revisión.
    assert any("Se le asignó" in n["mensaje"] for n in avisos(cliente(p["jurado2"], Rol.JURADO)))
    # Quien actúa no se notifica a sí mismo: quien registra no recibe la etapa de registro; el
    # segundo integrante sí.
    assert not any("Registro del proyecto de tesis" in n["mensaje"] for n in del_tesista)
    assert any("Registro del proyecto de tesis" in n["mensaje"] for n in avisos(t2))
