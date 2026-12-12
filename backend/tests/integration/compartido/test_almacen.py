"""Adaptadores de almacenamiento de documentos (T027; research R9, R16).

El adaptador S3 se prueba con `botocore.stub.Stubber`, sin MinIO ni red. La configuración de
produccion sin almacenamiento persistente se prueba en tests/test_arranque.py.
"""

import hashlib
import io
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import boto3
import pytest
from botocore.exceptions import EndpointConnectionError
from botocore.stub import ANY, Stubber

from modulos.compartido.dominio.errores import ReglaNegocioViolada, ServicioExternoNoDisponible
from modulos.compartido.infraestructura.almacen import (
    AlmacenS3,
    AlmacenSistemaArchivos,
    crear_almacen,
)

PDF = b"%PDF-1.7\n% documento ficticio de prueba\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32


@pytest.fixture
def local(tmp_path: Path) -> AlmacenSistemaArchivos:
    return AlmacenSistemaArchivos(str(tmp_path))


# --- Adaptador local -------------------------------------------------------------------------


@pytest.mark.parametrize(("nombre", "datos"), [("a.pdf", PDF), ("b.PNG", PNG), ("c.jpeg", JPG)])
def test_guarda_y_abre_con_sha256(local: AlmacenSistemaArchivos, nombre: str, datos: bytes) -> None:
    guardado = local.guardar(io.BytesIO(datos), nombre)
    assert guardado.sha256 == hashlib.sha256(datos).hexdigest()
    assert guardado.tamano == len(datos)
    assert local.existe(guardado.ruta)
    with local.abrir(guardado.ruta) as archivo:
        assert archivo.read() == datos
    assert local.generar_enlace_temporal(guardado.ruta) is None  # solo por el endpoint


@pytest.mark.parametrize(("nombre", "datos"), [("a.docx", PDF), ("a.exe", b"MZ"), ("a.pdf", PNG)])
def test_formato_no_permitido_indica_lo_aceptado(
    local: AlmacenSistemaArchivos, nombre: str, datos: bytes
) -> None:
    with pytest.raises(ReglaNegocioViolada) as error:
        local.guardar(io.BytesIO(datos), nombre)
    assert error.value.codigo == "ARCHIVO_FORMATO_NO_PERMITIDO"
    assert "PDF, JPG o PNG" in error.value.mensaje


def test_tamano_maximo_configurable(local: AlmacenSistemaArchivos, settings) -> None:
    settings.DOCUMENTO_TAMANO_MAXIMO_MB = 1
    grande = PDF + b"0" * (1024 * 1024)
    with pytest.raises(ReglaNegocioViolada) as error:
        local.guardar(io.BytesIO(grande), "grande.pdf")
    assert error.value.codigo == "ARCHIVO_DEMASIADO_GRANDE"
    assert "1 MB" in error.value.mensaje


def test_nunca_sobrescribe(local: AlmacenSistemaArchivos) -> None:
    primero = local.guardar(io.BytesIO(PDF), "mismo.pdf")
    segundo = local.guardar(io.BytesIO(PDF), "mismo.pdf")
    assert primero.ruta != segundo.ruta
    with local.abrir(primero.ruta) as archivo:
        assert archivo.read() == PDF


def test_crear_almacen_segun_storage_backend(settings, tmp_path: Path) -> None:
    settings.STORAGE_BACKEND = "local"
    settings.DOCUMENTOS_DIR = str(tmp_path)
    assert isinstance(crear_almacen(), AlmacenSistemaArchivos)


# --- Adaptador S3 con Stubber ----------------------------------------------------------------


@pytest.fixture
def s3():
    cliente = boto3.client(
        "s3", region_name="us-east-1", aws_access_key_id="ficticia",
        aws_secret_access_key="ficticia",
    )
    with Stubber(cliente) as stubber:
        yield AlmacenS3(cliente=cliente, bucket="bucket-ficticio"), stubber


def no_existe(stubber: Stubber) -> None:
    stubber.add_client_error("head_object", service_error_code="404", http_status_code=404)


def test_s3_guardado_correcto(s3) -> None:
    almacen, stubber = s3
    no_existe(stubber)
    stubber.add_response(
        "put_object", {},
        {"Bucket": "bucket-ficticio", "Key": ANY, "Body": PDF,
         "ContentType": "application/pdf", "ChecksumSHA256": ANY},
    )
    guardado = almacen.guardar(io.BytesIO(PDF), "a.pdf")
    assert guardado.sha256 == hashlib.sha256(PDF).hexdigest()
    stubber.assert_no_pending_responses()


def test_s3_enlace_temporal_de_60_segundos(s3) -> None:
    almacen, _ = s3
    url = almacen.generar_enlace_temporal("2026/12/doc.pdf")
    assert url is not None
    consulta = parse_qs(urlparse(url).query)
    assert consulta.get("X-Amz-Expires") == ["60"] or consulta.get("Expires")


@pytest.mark.parametrize(
    ("codigo_s3", "estado", "codigo_dominio"),
    [("AccessDenied", 403, "ALMACENAMIENTO_ACCESO_DENEGADO"),
     ("InternalError", 500, "ALMACENAMIENTO_NO_DISPONIBLE")],
)
def test_s3_errores_se_traducen_a_errores_de_dominio(
    s3, codigo_s3: str, estado: int, codigo_dominio: str
) -> None:
    almacen, stubber = s3
    no_existe(stubber)
    stubber.add_client_error("put_object", service_error_code=codigo_s3, http_status_code=estado)
    with pytest.raises(ServicioExternoNoDisponible) as error:
        almacen.guardar(io.BytesIO(PDF), "a.pdf")
    assert error.value.codigo == codigo_dominio
    assert "bucket" not in error.value.mensaje.lower()  # sin detalles técnicos


def test_s3_servicio_no_disponible(s3, monkeypatch: pytest.MonkeyPatch) -> None:
    almacen, _ = s3

    def caido(**_kwargs):
        raise EndpointConnectionError(endpoint_url="https://s3.ficticio")

    monkeypatch.setattr(almacen._cliente, "head_object", caido)
    with pytest.raises(ServicioExternoNoDisponible) as error:
        almacen.guardar(io.BytesIO(PDF), "a.pdf")
    assert error.value.codigo == "ALMACENAMIENTO_NO_DISPONIBLE"


def test_s3_valida_formato_antes_de_llamar_al_servicio(s3) -> None:
    almacen, stubber = s3
    with pytest.raises(ReglaNegocioViolada):
        almacen.guardar(io.BytesIO(b"texto"), "a.txt")
    stubber.assert_no_pending_responses()
