"""Adaptadores del puerto `AlmacenDocumentos` (T026; research R9).

- Solo PDF, JPG y PNG, comprobados por extensión y por contenido (firma del archivo).
- Tamaño máximo configurable (`DOCUMENTO_TAMANO_MAXIMO_MB`, 10 MB por defecto).
- SHA-256 de cada archivo.
- Nunca se sobrescribe un archivo: cada uno recibe una ruta nueva y, si ya existiera, se
  rechaza el guardado.

`AlmacenSistemaArchivos` guarda en el volumen persistente (`DOCUMENTOS_DIR`) y los archivos se
sirven solo por el endpoint autorizado. `AlmacenS3` usa la configuración y el cliente de
`django-storages` (boto3) y genera URL firmadas de 60 s.
"""

import hashlib
import io
import uuid
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any, BinaryIO

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage

from modulos.compartido.aplicacion.puertos import AlmacenDocumentos, ArchivoGuardado
from modulos.compartido.dominio.errores import ReglaNegocioViolada, ServicioExternoNoDisponible

FORMATOS = {
    ".pdf": ("application/pdf", (b"%PDF-",)),
    ".jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
}
ACEPTADOS = "PDF, JPG o PNG"


def tamano_maximo_bytes() -> int:
    return int(getattr(settings, "DOCUMENTO_TAMANO_MAXIMO_MB", 10)) * 1024 * 1024


def preparar(contenido: BinaryIO, nombre_original: str) -> tuple[bytes, str, str, str]:
    """Valida el archivo y devuelve (datos, extensión, tipo de contenido, sha256)."""
    extension = PurePosixPath(nombre_original.lower()).suffix
    if extension not in FORMATOS:
        raise ReglaNegocioViolada(
            f"Formato no permitido. Solo se aceptan archivos {ACEPTADOS}.",
            codigo="ARCHIVO_FORMATO_NO_PERMITIDO",
            campos={"archivo": [f"Solo se aceptan archivos {ACEPTADOS}."]},
        )
    maximo = tamano_maximo_bytes()
    datos = contenido.read(maximo + 1)
    if len(datos) > maximo:
        limite = maximo // (1024 * 1024)
        raise ReglaNegocioViolada(
            f"El archivo supera el tamaño máximo de {limite} MB.",
            codigo="ARCHIVO_DEMASIADO_GRANDE",
            campos={"archivo": [f"El tamaño máximo es {limite} MB."]},
        )
    tipo, firmas = FORMATOS[extension]
    if not any(datos.startswith(firma) for firma in firmas):
        raise ReglaNegocioViolada(
            f"El contenido no corresponde a un archivo {ACEPTADOS} válido.",
            codigo="ARCHIVO_FORMATO_NO_PERMITIDO",
            campos={"archivo": [f"Solo se aceptan archivos {ACEPTADOS}."]},
        )
    return datos, extension, tipo, hashlib.sha256(datos).hexdigest()


def ruta_nueva(extension: str) -> str:
    hoy = datetime.now(UTC)
    return f"{hoy:%Y/%m}/{uuid.uuid4().hex}{extension}"


class AlmacenSistemaArchivos:
    def __init__(self, ubicacion: str | None = None) -> None:
        self._storage = FileSystemStorage(location=ubicacion or settings.DOCUMENTOS_DIR)

    def guardar(self, contenido: BinaryIO, nombre_original: str) -> ArchivoGuardado:
        datos, extension, tipo, sha256 = preparar(contenido, nombre_original)
        ruta = ruta_nueva(extension)
        if self._storage.exists(ruta):
            raise ReglaNegocioViolada("El archivo ya existe y no se sobrescribe.",
                                      codigo="ARCHIVO_EXISTENTE")
        guardada = self._storage.save(ruta, ContentFile(datos))
        if guardada != ruta:  # FileSystemStorage nunca reemplaza: renombra
            raise ReglaNegocioViolada("El archivo ya existe y no se sobrescribe.",
                                      codigo="ARCHIVO_EXISTENTE")
        return ArchivoGuardado(ruta=ruta, sha256=sha256, tamano=len(datos), tipo_contenido=tipo)

    def abrir(self, ruta: str) -> BinaryIO:
        archivo: BinaryIO = self._storage.open(ruta, "rb")
        return archivo

    def existe(self, ruta: str) -> bool:
        return self._storage.exists(ruta)

    def generar_enlace_temporal(self, ruta: str, segundos: int = 60) -> str | None:
        return None  # se sirve solo por el endpoint autorizado (research R9)


class AlmacenS3:
    def __init__(self, cliente: Any = None, bucket: str | None = None) -> None:
        if cliente is None:
            from storages.backends.s3 import S3Storage

            storage = S3Storage(
                bucket_name=settings.S3_BUCKET,
                endpoint_url=settings.S3_ENDPOINT_URL or None,
                region_name=settings.S3_REGION or None,
                access_key=settings.S3_ACCESS_KEY_ID,
                secret_key=settings.S3_SECRET_ACCESS_KEY,
                default_acl="private",
                file_overwrite=False,
                querystring_auth=True,
                addressing_style=settings.S3_ESTILO_DIRECCION or None,
            )
            cliente = storage.connection.meta.client
        self._cliente = cliente
        self._bucket = bucket or settings.S3_BUCKET

    def _no_disponible(self, error: Exception) -> ServicioExternoNoDisponible:
        detalle = ""
        if isinstance(error, ClientError):
            detalle = str(error.response.get("Error", {}).get("Code", ""))
        codigo = "ALMACENAMIENTO_ACCESO_DENEGADO" if detalle == "AccessDenied" else (
            "ALMACENAMIENTO_NO_DISPONIBLE"
        )
        return ServicioExternoNoDisponible(
            "El almacenamiento de documentos no está disponible. Intente nuevamente más tarde.",
            codigo=codigo,
        )

    def existe(self, ruta: str) -> bool:
        try:
            self._cliente.head_object(Bucket=self._bucket, Key=ruta)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise self._no_disponible(error) from error
        except BotoCoreError as error:
            raise self._no_disponible(error) from error
        return True

    def guardar(self, contenido: BinaryIO, nombre_original: str) -> ArchivoGuardado:
        datos, extension, tipo, sha256 = preparar(contenido, nombre_original)
        ruta = ruta_nueva(extension)
        if self.existe(ruta):
            raise ReglaNegocioViolada("El archivo ya existe y no se sobrescribe.",
                                      codigo="ARCHIVO_EXISTENTE")
        try:
            self._cliente.put_object(
                Bucket=self._bucket, Key=ruta, Body=datos, ContentType=tipo,
                ChecksumSHA256=_sha256_base64(datos),
            )
        except (ClientError, BotoCoreError) as error:
            raise self._no_disponible(error) from error
        return ArchivoGuardado(ruta=ruta, sha256=sha256, tamano=len(datos), tipo_contenido=tipo)

    def abrir(self, ruta: str) -> BinaryIO:
        try:
            respuesta = self._cliente.get_object(Bucket=self._bucket, Key=ruta)
            return io.BytesIO(respuesta["Body"].read())
        except (ClientError, BotoCoreError) as error:
            raise self._no_disponible(error) from error

    def generar_enlace_temporal(self, ruta: str, segundos: int = 60) -> str | None:
        try:
            url: str = self._cliente.generate_presigned_url(
                "get_object", Params={"Bucket": self._bucket, "Key": ruta}, ExpiresIn=segundos
            )
        except (ClientError, BotoCoreError) as error:
            raise self._no_disponible(error) from error
        return url


def _sha256_base64(datos: bytes) -> str:
    import base64

    return base64.b64encode(hashlib.sha256(datos).digest()).decode()


def crear_almacen() -> AlmacenDocumentos:
    """Adaptador elegido por STORAGE_BACKEND (research R9)."""
    if settings.STORAGE_BACKEND == "s3":
        return AlmacenS3()
    return AlmacenSistemaArchivos()
