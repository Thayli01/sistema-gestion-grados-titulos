"""Comando `cargar_demo` (T052; Principio X). Requiere PostgreSQL."""

from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from demo.datos_bachiller import ESTUDIANTES_EXPEDIENTES
from demo.datos_plazos import ESTUDIANTES_PLAZOS
from demo.datos_titulacion import DOCENTES as DOCENTES_TITULACION
from demo.datos_titulacion import TESISTAS
from demo.fabricas import APELLIDOS, CUENTAS
from modulos.catalogos.infraestructura.modelos import (
    DiaNoLaborable,
    EscuelaProfesional,
    Facultad,
    TipoRequisito,
)
from modulos.expedientes.infraestructura.modelos import Documento, Expediente
from modulos.identidad.infraestructura.modelos import (
    AsignacionRol,
    Docente,
    Estudiante,
    Rol,
    Usuario,
)

pytestmark = pytest.mark.django_db
CLAVE = "Clave-demo-ficticia-321"


@pytest.fixture(autouse=True)
def documentos_temporales(settings, tmp_path) -> None:  # type: ignore[no-untyped-def]
    settings.DOCUMENTOS_DIR = str(tmp_path)
    settings.STORAGE_BACKEND = "local"


@pytest.fixture
def desarrollo(settings, monkeypatch: pytest.MonkeyPatch) -> None:
    settings.ENTORNO = "desarrollo"
    monkeypatch.setenv("DEMO_CLAVE_USUARIOS", CLAVE)


def conteos() -> tuple[int, ...]:
    return (
        Facultad.objects.count(),
        EscuelaProfesional.objects.count(),
        Usuario.objects.count(),
        AsignacionRol.objects.count(),
        Estudiante.objects.count(),
        Docente.objects.count(),
        DiaNoLaborable.objects.count(),
        Expediente.objects.count(),
        Documento.objects.count(),
        TipoRequisito.objects.count(),
    )


def test_carga_una_cuenta_por_rol_y_es_idempotente(desarrollo: None) -> None:
    salida = StringIO()
    call_command("cargar_demo", stdout=salida)
    assert CLAVE not in salida.getvalue()
    primera = conteos()
    call_command("cargar_demo", stdout=StringIO())
    assert conteos() == primera

    assert Facultad.objects.count() == 1
    escuelas = EscuelaProfesional.objects.order_by("codigo")
    assert [e.permite_tesis_grupal for e in escuelas] == [False, True]
    roles = set(AsignacionRol.objects.values_list("rol", flat=True))
    assert roles == {r.value for r in Rol}
    doble = Usuario.objects.get(dni="90000008")
    assert set(doble.asignaciones.values_list("rol", flat=True)) == {
        "MESA_PARTES",
        "PERSONAL_ADMINISTRATIVO",
    }
    # Bachiller (cuentas por rol y estudiantes de los expedientes) y titulación (tesistas y
    # docentes, T109).
    assert Usuario.objects.count() == (
        len(CUENTAS) + len(ESTUDIANTES_EXPEDIENTES) + len(TESISTAS) + len(DOCENTES_TITULACION)
        + len(ESTUDIANTES_PLAZOS)
    )
    assert all(u.check_password(CLAVE) for u in Usuario.objects.all())
    assert all(u.correo.endswith("@demo.test") for u in Usuario.objects.all())
    assert DiaNoLaborable.objects.count() == 2

    # T071: expedientes ficticios de bachiller en distintas etapas.
    estados = dict(
        Expediente.objects.values_list("integrantes__estudiante__usuario__dni", "estado")
    )
    assert all(estados[e[0]] == e[4] for e in ESTUDIANTES_EXPEDIENTES)
    assert Expediente.objects.filter(estado="EN_FACULTAD").get().etapa_actual.vence is not None

    # Art. 9 y 10 i): la certificación del INDI solo para el programa sin idiomas en su plan.
    idioma = TipoRequisito.objects.get(codigo="BAC_IDIOMA_INDI", vigente=True)
    assert idioma.escuela.codigo == "DEMO-CIV"
    generales = TipoRequisito.objects.filter(procedimiento="BACHILLER", escuela=None, vigente=True)
    assert generales.count() == 8
    assert not generales.filter(descripcion__icontains="pendiente").exists()


def _sin_textos_de_demostracion() -> None:
    patron = r"(?i)demo|demostraci"
    assert not Usuario.objects.filter(apellido_paterno__regex=patron).exists()
    assert not Usuario.objects.filter(apellido_materno__regex=patron).exists()
    assert not Usuario.objects.filter(nombres__regex=patron).exists()
    assert not Facultad.objects.filter(nombre__regex=patron).exists()
    assert not EscuelaProfesional.objects.filter(nombre__regex=patron).exists()
    assert not DiaNoLaborable.objects.filter(descripcion__regex=patron).exists()


def test_nombres_y_descripciones_sin_demo(desarrollo: None) -> None:
    """Los nombres visibles no dicen «Demo»; los identificadores de las pruebas se conservan."""
    call_command("cargar_demo", stdout=StringIO())
    _sin_textos_de_demostracion()
    assert set(Usuario.objects.values_list("dni", flat=True)) == set(APELLIDOS)
    assert Facultad.objects.get().codigo == "DEMO-FI"
    assert Facultad.objects.get().nombre == "Facultad de Ingeniería"
    assert Estudiante.objects.filter(codigo="DEMO-0001").exists()
    assert all(u.correo.endswith("@demo.test") for u in Usuario.objects.all())


def test_actualiza_los_textos_de_cargas_anteriores_sin_duplicar(desarrollo: None) -> None:
    """Una base cargada con los textos anteriores queda con los actuales, sin filas nuevas, sin
    cambiar claves ni relaciones, y sin tocar lo editado por un administrador."""
    call_command("cargar_demo", stdout=StringIO())
    # Simula una carga anterior: los mismos registros con los textos de antes.
    Usuario.objects.filter(dni__in=list(APELLIDOS)[:-1]).update(
        apellido_paterno="Demo", apellido_materno="Ficticia"
    )
    editado = Usuario.objects.get(dni=list(APELLIDOS)[-1])
    editado.apellido_paterno, editado.apellido_materno = "Editado", "Por Administrador"
    editado.save()
    Facultad.objects.filter(codigo="DEMO-FI").update(nombre="Facultad de Ingeniería (demostración)")
    EscuelaProfesional.objects.filter(codigo="DEMO-SIS").update(
        nombre="Escuela de Sistemas (demostración)"
    )
    EscuelaProfesional.objects.filter(codigo="DEMO-CIV").update(nombre="Otro nombre editado")
    DiaNoLaborable.objects.update(descripcion="Día no laborable de demostración")
    antes = conteos()
    ids = dict(Usuario.objects.values_list("dni", "id"))
    asignaciones = sorted(AsignacionRol.objects.values_list("id", "usuario_id", "rol"))
    estados = dict(Expediente.objects.values_list("codigo", "estado"))

    call_command("cargar_demo", stdout=StringIO())

    assert conteos() == antes
    assert dict(Usuario.objects.values_list("dni", "id")) == ids
    assert sorted(AsignacionRol.objects.values_list("id", "usuario_id", "rol")) == asignaciones
    assert dict(Expediente.objects.values_list("codigo", "estado")) == estados
    for dni, (paterno, materno) in list(APELLIDOS.items())[:-1]:
        usuario = Usuario.objects.get(dni=dni)
        assert (usuario.apellido_paterno, usuario.apellido_materno) == (paterno, materno)
    editado.refresh_from_db()
    assert (editado.apellido_paterno, editado.apellido_materno) == ("Editado", "Por Administrador")
    assert Facultad.objects.get(codigo="DEMO-FI").nombre == "Facultad de Ingeniería"
    assert EscuelaProfesional.objects.get(codigo="DEMO-SIS").nombre == (
        "Escuela Profesional de Ingeniería de Sistemas"
    )
    assert EscuelaProfesional.objects.get(codigo="DEMO-CIV").nombre == "Otro nombre editado"
    assert set(DiaNoLaborable.objects.values_list("descripcion", flat=True)) == {
        "Día no laborable institucional"
    }


def test_se_niega_fuera_de_desarrollo(settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_CLAVE_USUARIOS", CLAVE)
    for entorno in ("produccion", "pruebas"):
        settings.ENTORNO = entorno
        with pytest.raises(CommandError, match="desarrollo"):
            call_command("cargar_demo")
    assert not Usuario.objects.exists()


@pytest.mark.parametrize("clave", ["", "123"])
def test_exige_una_clave_valida(
    desarrollo: None, monkeypatch: pytest.MonkeyPatch, clave: str
) -> None:
    monkeypatch.setenv("DEMO_CLAVE_USUARIOS", clave)
    with pytest.raises(CommandError, match="DEMO_CLAVE_USUARIOS"):
        call_command("cargar_demo")
    assert not Usuario.objects.exists()


def test_expedientes_vencido_y_por_vencer_sin_tocar_los_demas(desarrollo: None) -> None:
    """T124 (quickstart V12–V14): un expediente con plazo vencido y otro por vencer, la fecha
    fijada restituida y las alertas que registra revisar_plazos; los estados no cambian."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from modulos.compartido.infraestructura.fecha_fijada import leer_fecha_fijada
    from modulos.compartido.infraestructura.reloj import RelojSistema
    from modulos.expedientes.infraestructura.repositorios import CalendarioCatalogos
    from modulos.plazos.dominio.alertas import dias_habiles_restantes
    from modulos.plazos.infraestructura.modelos import AlertaPlazo

    call_command("cargar_demo", stdout=StringIO())
    assert leer_fecha_fijada() is None  # se restituyó la de antes (ninguna)
    ahora = RelojSistema().ahora()
    lima = ZoneInfo("America/Lima")
    calendario = CalendarioCatalogos().calendario()
    por_dni = {
        e.integrantes.get().estudiante.usuario.dni: e
        for e in Expediente.objects.filter(integrantes__estudiante__usuario__dni__in=[
            d for d, *_ in ESTUDIANTES_PLAZOS
        ])
    }
    vencido, por_vencer = por_dni["90000015"], por_dni["90000016"]
    assert vencido.estado == por_vencer.estado == "EN_COMISION"
    assert vencido.etapa_actual.vence < ahora
    assert por_vencer.etapa_actual.vence > ahora
    vence = por_vencer.etapa_actual.vence.astimezone(lima).date()
    assert dias_habiles_restantes(calendario, ahora.astimezone(lima).date(), vence) <= 2
    antes = dict(Expediente.objects.values_list("codigo", "estado"))
    call_command("revisar_plazos", stdout=StringIO())
    tipos = dict(AlertaPlazo.objects.values_list("etapa__expediente__codigo", "tipo"))
    assert tipos[vencido.codigo] == "VENCIDO" and tipos[por_vencer.codigo] == "POR_VENCER"
    assert dict(Expediente.objects.values_list("codigo", "estado")) == antes
    # V14: 15 días hábiles desde el 05/03/2027 cruzan el día no laborable del 15/03/2027.
    inicio = datetime(2027, 3, 5, 10, tzinfo=lima)
    assert calendario.vencimiento(inicio, 15, "DIAS_HABILES").fecha_hora.date().isoformat() == (
        "2027-03-29"
    )
