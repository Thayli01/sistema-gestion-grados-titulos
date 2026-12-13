"""Caché de catálogos en Redis (T031; research R11; Constitución, Principio VI).

Requiere PostgreSQL y Redis reales (servicio `redis` de Compose). Las claves de las pruebas usan
el prefijo "pruebas" (settings de pruebas) y `tests/conftest.py` las borra antes de cada prueba,
sin tocar las claves de desarrollo ("gt").

La clave incluye la versión del catálogo, guardada en PostgreSQL (`catalogos_version_cache`):
cada "réplica" o "proceso" de estas pruebas es una instancia nueva del servicio y del adaptador
de Redis, sin memoria compartida; solo comparten PostgreSQL y Redis, como las réplicas reales.
"""

import datetime
import threading
import time

import pytest
from django.conf import settings
from django.core.cache import caches
from django.core.management import call_command
from django.db import connection, transaction
from django.test import override_settings
from django.test.utils import CaptureQueriesContext

from modulos.catalogos.aplicacion.puertos import Catalogo, Fila
from modulos.catalogos.aplicacion.servicios import TTL_SEGUNDOS, ServicioCatalogos, clave_de
from modulos.catalogos.infraestructura import invalidacion
from modulos.catalogos.infraestructura.cache import PAUSA_TRAS_FALLO, CacheCatalogosRedis
from modulos.catalogos.infraestructura.lector import LectorCatalogosOrm
from modulos.catalogos.infraestructura.modelos import (
    AlcanceDiaNoLaborable,
    DiaNoLaborable,
    EscuelaProfesional,
    Facultad,
    ParametroPlazo,
    Procedimiento,
    TipoDato,
    TipoRequisito,
    UnidadPlazo,
)
from modulos.catalogos.infraestructura.versiones import VersionesCatalogosPg

pytestmark = pytest.mark.django_db

# Misma configuración que la real (tiempos de espera y reintentos), con un puerto cerrado.
REDIS_CERRADO = {"default": {**settings.CACHES["default"], "LOCATION": "redis://127.0.0.1:1/0"}}


def cliente_redis():
    return caches["default"]._cache.get_client(write=True)


def version(catalogo: Catalogo) -> int:
    return VersionesCatalogosPg().actual(catalogo)


def clave_redis(catalogo: Catalogo, v: int | None = None) -> str:
    v = version(catalogo) if v is None else v
    return caches["default"].make_and_validate_key(clave_de(catalogo, v))


def en_cache(catalogo: Catalogo, v: int | None = None) -> bool:
    return bool(cliente_redis().exists(clave_redis(catalogo, v)))


def valor_en_cache(catalogo: Catalogo, v: int) -> list[Fila] | None:
    return caches["default"].get(clave_de(catalogo, v))


def nueva_replica(lector=None) -> ServicioCatalogos:
    """Un proceso nuevo: sin pausa ni estado en memoria de ningún otro."""
    return ServicioCatalogos(
        lector or LectorCatalogosOrm(), CacheCatalogosRedis(), VersionesCatalogosPg()
    )


@pytest.fixture
def servicio() -> ServicioCatalogos:
    return invalidacion.obtener_servicio()


@pytest.fixture
def facultad() -> Facultad:
    return Facultad.objects.create(codigo="FCF", nombre="Facultad Ficticia de Prueba")


@pytest.fixture
def escuela(facultad: Facultad) -> EscuelaProfesional:
    return EscuelaProfesional.objects.create(
        facultad=facultad, codigo="EFP", nombre="Escuela Ficticia de Prueba"
    )


def nombres(servicio: ServicioCatalogos) -> list[str]:
    return [f["nombre"] for f in servicio.facultades(solo_activas=False)]


# --- Lectura con caché -------------------------------------------------------------------------


def test_una_clave_por_catalogo_completo_y_version_con_ttl_de_una_hora(servicio, facultad):
    servicio.listar(Catalogo.FACULTADES)

    clave = clave_redis(Catalogo.FACULTADES)
    assert clave == f"pruebas:1:catalogos:facultades:v{version(Catalogo.FACULTADES)}"
    assert 0 < cliente_redis().ttl(clave) <= TTL_SEGUNDOS
    # En Redis solo hay claves de catálogos (Redis exclusivo para la caché de catálogos).
    claves = [c.decode() for c in cliente_redis().scan_iter(match="pruebas:*")]
    assert claves == [clave]


def test_todas_las_claves_tienen_ttl(servicio, escuela):
    for catalogo in Catalogo:
        servicio.listar(catalogo)
    claves = list(cliente_redis().scan_iter(match="pruebas:*"))
    assert len(claves) == len(Catalogo)
    assert all(0 < cliente_redis().ttl(c) <= TTL_SEGUNDOS for c in claves)


def test_la_segunda_lectura_solo_consulta_la_version(servicio, facultad):
    with CaptureQueriesContext(connection) as primera:
        datos = servicio.facultades()
    with CaptureQueriesContext(connection) as segunda:
        assert servicio.facultades() == datos
    assert len(primera) == 2  # versión + catálogo
    # Con la caché, solo una lectura por clave primaria de la versión; nunca la tabla del catálogo.
    assert len(segunda) == 1
    assert "catalogos_version_cache" in segunda[0]["sql"]
    assert "catalogos_facultad" not in segunda[0]["sql"]
    assert datos == [
        {"id": facultad.pk, "codigo": "FCF", "nombre": "Facultad Ficticia de Prueba",
         "activa": True}
    ]


def test_todos_los_catalogos_se_leen_y_guardan(servicio, escuela):
    DiaNoLaborable.objects.create(
        fecha=datetime.date(2027, 3, 17), descripcion="Feriado ficticio",
        alcance=AlcanceDiaNoLaborable.INSTITUCIONAL,
    )
    for catalogo in Catalogo:
        servicio.listar(catalogo)
        assert en_cache(catalogo), catalogo
    # Las fechas vuelven de Redis como `date`.
    assert servicio.dias_no_laborables() == [datetime.date(2027, 3, 17)]


# --- Invalidación ------------------------------------------------------------------------------


def test_guardar_invalida(servicio, facultad):
    assert nombres(servicio) == ["Facultad Ficticia de Prueba"]
    anterior = version(Catalogo.FACULTADES)
    facultad.nombre = "Facultad Ficticia Renombrada"
    facultad.save()
    assert version(Catalogo.FACULTADES) > anterior
    assert not en_cache(Catalogo.FACULTADES, anterior)  # la clave anterior se libera
    assert nombres(servicio) == ["Facultad Ficticia Renombrada"]


def test_crear_y_borrar_invalidan(servicio, facultad):
    servicio.listar(Catalogo.FACULTADES)
    otra = Facultad.objects.create(codigo="FC2", nombre="Otra Facultad Ficticia")
    assert len(nombres(servicio)) == 2
    otra.delete()
    assert nombres(servicio) == ["Facultad Ficticia de Prueba"]
    Facultad.objects.filter(codigo="FCF").delete()  # QuerySet.delete envía post_delete
    assert nombres(servicio) == []


def test_solo_se_invalida_el_catalogo_modificado(servicio, escuela):
    servicio.listar(Catalogo.FACULTADES)
    servicio.listar(Catalogo.ESCUELAS)
    escuela.nombre = "Escuela Renombrada"
    escuela.save()
    assert en_cache(Catalogo.FACULTADES)
    assert not en_cache(Catalogo.ESCUELAS)


def test_update_masivo_invalida(servicio, facultad):
    servicio.listar(Catalogo.FACULTADES)
    Facultad.objects.filter(pk=facultad.pk).update(activa=False)
    assert servicio.facultades() == []


def test_bulk_create_y_bulk_update_invalidan(servicio, facultad):
    servicio.listar(Catalogo.FACULTADES)
    Facultad.objects.bulk_create(
        [Facultad(codigo="FB1", nombre="Masiva 1"), Facultad(codigo="FB2", nombre="Masiva 2")]
    )
    assert len(nombres(servicio)) == 3

    masivas = list(Facultad.objects.filter(codigo__startswith="FB"))
    for f in masivas:
        f.nombre = f.nombre + " (editada)"
    Facultad.objects.bulk_update(masivas, ["nombre"])
    assert "Masiva 1 (editada)" in nombres(servicio)


def test_sql_directo_requiere_el_comando(servicio, facultad):
    servicio.listar(Catalogo.FACULTADES)
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE catalogos_facultad SET nombre = %s WHERE id = %s",
            ["Cambiada por SQL", facultad.pk],
        )
    assert nombres(servicio) == ["Facultad Ficticia de Prueba"]  # sin señal: sigue en caché

    call_command("invalidar_cache_catalogos", "facultades")
    assert nombres(servicio) == ["Cambiada por SQL"]


def test_comando_sin_argumentos_invalida_todos(servicio, escuela):
    for catalogo in Catalogo:
        servicio.listar(catalogo)
    call_command("invalidar_cache_catalogos")
    assert not any(en_cache(c) for c in Catalogo)


def test_post_migrate_invalida_todos(servicio, escuela):
    from django.apps import apps
    from django.db.models.signals import post_migrate

    for catalogo in Catalogo:
        servicio.listar(catalogo)
    config = apps.get_app_config("catalogos")
    post_migrate.send(sender=config, app_config=config, verbosity=0, interactive=False,
                      using="default", apps=apps, plan=[])
    assert not any(en_cache(c) for c in Catalogo)


def test_modificacion_revertida_no_deja_datos_fantasma(servicio, facultad):
    """La versión se revierte con la transacción, pero el valor de la secuencia no se reutiliza:
    lo que se guardó en Redis dentro de la transacción revertida no vuelve a leerse."""
    assert nombres(servicio) == ["Facultad Ficticia de Prueba"]
    original = version(Catalogo.FACULTADES)

    with pytest.raises(RuntimeError), transaction.atomic():
        facultad.nombre = "Cambio que se revierte"
        facultad.save()
        dentro = version(Catalogo.FACULTADES)
        assert nombres(servicio) == ["Cambio que se revierte"]  # guardado bajo `dentro`
        raise RuntimeError

    assert version(Catalogo.FACULTADES) == original
    assert nombres(servicio) == ["Facultad Ficticia de Prueba"]

    Facultad.objects.filter(pk=facultad.pk).update(nombre="Cambio confirmado")
    assert version(Catalogo.FACULTADES) not in (original, dentro)
    assert nombres(servicio) == ["Cambio confirmado"]


# --- Carrera: lectura lenta frente a una modificación de otra réplica -------------------------


class LectorQueEspera:
    """Lee el catálogo y se detiene antes de que el servicio lo guarde en la caché."""

    def __init__(self) -> None:
        self.leido = threading.Event()
        self.continuar = threading.Event()

    def leer(self, catalogo: Catalogo) -> list[Fila]:
        filas = LectorCatalogosOrm().leer(catalogo)
        self.leido.set()
        assert self.continuar.wait(10)
        return filas


@pytest.mark.django_db(transaction=True)
def test_lectura_iniciada_antes_de_una_modificacion_no_publica_datos_antiguos():
    """Réplica A lee datos antiguos de PostgreSQL; réplica B modifica (y confirma) e invalida;
    A termina y guarda lo que leyó. Las lecturas posteriores no deben ver los datos antiguos."""
    facultad = Facultad.objects.create(codigo="FCR", nombre="Antes de la carrera")
    version_inicial = version(Catalogo.FACULTADES)
    lector = LectorQueEspera()
    resultado: dict[str, object] = {}

    def replica_a() -> None:
        try:
            resultado["leido"] = nombres(nueva_replica(lector))
        except Exception as error:  # noqa: BLE001 - se revisa en el hilo principal
            resultado["error"] = error
        finally:
            connection.close()

    hilo = threading.Thread(target=replica_a)
    hilo.start()
    assert lector.leido.wait(10)

    # Réplica B: otra conexión (este hilo), en autocommit: la modificación se confirma ya.
    facultad.nombre = "Después de la carrera"
    facultad.save()
    nueva_replica().invalidar([Catalogo.FACULTADES])  # una invalidación más, explícita
    lector.continuar.set()
    hilo.join(10)

    assert "error" not in resultado
    assert resultado["leido"] == ["Antes de la carrera"]  # A leyó antes de la modificación
    # A guardó los datos antiguos, pero bajo la versión anterior, que ya nadie lee:
    assert [f["nombre"] for f in valor_en_cache(Catalogo.FACULTADES, version_inicial)] == [
        "Antes de la carrera"
    ]
    assert version(Catalogo.FACULTADES) > version_inicial
    assert nombres(nueva_replica()) == ["Después de la carrera"]
    assert nombres(nueva_replica()) == ["Después de la carrera"]  # ahora desde la caché
    assert en_cache(Catalogo.FACULTADES)


# --- Invalidación con Redis caído, recuperada por otra réplica o tras reiniciar --------------


def modificar_con_redis_caido(facultad: Facultad, nombre: str, caplog) -> None:
    """La réplica que modifica no puede llegar a Redis: el borrado de la clave falla."""
    with override_settings(CACHES=REDIS_CERRADO):
        invalidacion._cache = CacheCatalogosRedis()  # el proceso de esa réplica
        facultad.nombre = nombre
        facultad.save()
    assert "Caché de catálogos no disponible" in caplog.text


def test_invalidacion_durante_caida_de_redis_la_ve_otra_replica(facultad, caplog, monkeypatch):
    monkeypatch.setattr(invalidacion, "_cache", invalidacion._cache)
    replica_b = nueva_replica()
    assert nombres(replica_b) == ["Facultad Ficticia de Prueba"]
    anterior = version(Catalogo.FACULTADES)

    modificar_con_redis_caido(facultad, "Modificada con Redis caído", caplog)

    # El borrado no llegó a Redis: la clave antigua sigue ahí, con los datos antiguos...
    assert [f["nombre"] for f in valor_en_cache(Catalogo.FACULTADES, anterior)] == [
        "Facultad Ficticia de Prueba"
    ]
    # ...pero la invalidación quedó en PostgreSQL: la otra réplica, con Redis ya disponible,
    # lee la versión nueva y no sirve el valor antiguo.
    assert version(Catalogo.FACULTADES) > anterior
    assert nombres(replica_b) == ["Modificada con Redis caído"]


def test_invalidacion_se_recupera_tras_reiniciar_la_replica_que_la_registro(
    facultad, caplog, monkeypatch
):
    monkeypatch.setattr(invalidacion, "_cache", invalidacion._cache)
    assert nombres(invalidacion.obtener_servicio()) == ["Facultad Ficticia de Prueba"]

    modificar_con_redis_caido(facultad, "Modificada antes del reinicio", caplog)
    assert invalidacion._cache._pausa_hasta > 0  # ese proceso quedó en pausa

    # Reinicio: el proceso pierde todo su estado en memoria.
    invalidacion._cache = CacheCatalogosRedis()
    servicio = invalidacion.obtener_servicio()
    assert nombres(servicio) == ["Modificada antes del reinicio"]
    # La lectura correcta queda en la caché bajo la versión nueva y se sirve desde ella.
    assert [f["nombre"] for f in valor_en_cache(Catalogo.FACULTADES,
                                                version(Catalogo.FACULTADES))] == [
        "Modificada antes del reinicio"
    ]
    with CaptureQueriesContext(connection) as consultas:
        assert nombres(servicio) == ["Modificada antes del reinicio"]
    assert len(consultas) == 1  # solo la versión


# --- Consultas con ajuste por escuela ----------------------------------------------------------


def test_parametro_plazo_de_la_escuela_reemplaza_al_general(servicio, escuela):
    datos = {
        "descripcion": "Plazo ficticio",
        "articulo": "Art. X",
        "unidad": UnidadPlazo.DIAS_HABILES,
    }
    ParametroPlazo.objects.create(codigo="PLAZO_FICTICIO", cantidad=15, **datos)
    ParametroPlazo.objects.create(codigo="PLAZO_FICTICIO", cantidad=10, escuela=escuela, **datos)

    assert servicio.parametro_plazo("PLAZO_FICTICIO")["cantidad"] == 15
    assert servicio.parametro_plazo("PLAZO_FICTICIO", escuela.pk)["cantidad"] == 10
    assert servicio.parametro_plazo("PLAZO_FICTICIO", escuela.pk + 1000)["cantidad"] == 15
    assert servicio.parametro_plazo("NO_EXISTE") is None


REQUISITO = {"procedimiento": Procedimiento.BACHILLER, "articulo": "Art. X",
             "tipo_dato": TipoDato.DATO}


def test_requisitos_vigentes_con_ajuste_por_escuela(servicio, escuela):
    TipoRequisito.objects.create(codigo="REQ_A", descripcion="General A", **REQUISITO)
    TipoRequisito.objects.create(codigo="REQ_B", descripcion="General B", **REQUISITO)
    TipoRequisito.objects.create(codigo="REQ_C", descripcion="No vigente", vigente=False,
                                 **REQUISITO)
    TipoRequisito.objects.create(codigo="REQ_A", descripcion="Propio A", escuela=escuela,
                                 **REQUISITO)

    general = servicio.requisitos(Procedimiento.BACHILLER)
    assert [r["descripcion"] for r in general] == ["General A", "General B"]
    propio = servicio.requisitos(Procedimiento.BACHILLER, escuela_id=escuela.pk)
    assert [r["descripcion"] for r in propio] == ["Propio A", "General B"]
    assert servicio.requisitos(Procedimiento.TITULACION_TESIS) == []


def test_requisito_de_escuela_no_vigente_no_oculta_al_general(servicio, escuela):
    """Regla actual (documentada en `ServicioCatalogos.requisitos` y data-model §2): un requisito
    no vigente se ignora, como si no existiera."""
    TipoRequisito.objects.create(codigo="REQ_A", descripcion="General A", **REQUISITO)
    TipoRequisito.objects.create(codigo="REQ_A", descripcion="Propio A retirado",
                                 escuela=escuela, vigente=False, **REQUISITO)

    propio = servicio.requisitos(Procedimiento.BACHILLER, escuela_id=escuela.pk)
    assert [r["descripcion"] for r in propio] == ["General A"]


# --- Redis no disponible -----------------------------------------------------------------------


def test_sin_redis_se_lee_de_postgresql_sin_interrumpir(facultad, caplog, monkeypatch):
    monkeypatch.setattr(invalidacion, "_cache", invalidacion._cache)
    with override_settings(CACHES=REDIS_CERRADO):
        invalidacion._cache = CacheCatalogosRedis()
        servicio = invalidacion.obtener_servicio()
        inicio = time.monotonic()
        assert nombres(servicio) == ["Facultad Ficticia de Prueba"]
        facultad.nombre = "Renombrada sin Redis"
        facultad.save()  # la invalidación no falla
        assert nombres(servicio) == ["Renombrada sin Redis"]
        assert time.monotonic() - inicio < 3
    assert "Caché de catálogos no disponible" in caplog.text


def test_tras_un_fallo_no_reintenta_durante_la_pausa(facultad):
    reloj = [1000.0]
    with override_settings(CACHES=REDIS_CERRADO):
        cache = CacheCatalogosRedis(reloj=lambda: reloj[0])
        assert cache.obtener("catalogos:facultades:v1") is None
        assert cache._pausa_hasta == 1000.0 + PAUSA_TRAS_FALLO

        inicio = time.monotonic()
        for _ in range(50):
            assert cache.obtener("catalogos:facultades:v1") is None
        assert time.monotonic() - inicio < 0.1  # sin esperar el tiempo de espera de Redis

        reloj[0] += PAUSA_TRAS_FALLO  # pasada la pausa, vuelve a intentarlo
        assert cache.obtener("catalogos:facultades:v1") is None
        assert cache._pausa_hasta == reloj[0] + PAUSA_TRAS_FALLO
