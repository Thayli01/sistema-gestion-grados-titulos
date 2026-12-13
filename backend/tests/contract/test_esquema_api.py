"""Prueba de contrato base (T022; research R13, R15): el esquema que genera drf-spectacular es
compatible con `specs/001-gestion-grados-titulos/contracts/api-sistema.yaml` en todas las rutas
implementadas. Para cada ruta y método publicados se exige que existan en el contrato con el
mismo conjunto de códigos de respuesta (incluidos los 400, 403, 404 y 409 del núcleo de
expedientes), y que las rutas del núcleo que el contrato describe estén implementadas.

El contrato está fuera de `backend/`: se busca junto al repositorio (así lo encuentra la CI, que
trabaja sobre el repositorio completo) o en `CONTRATO_API`. La imagen de Docker solo copia
`backend/`, por eso el servicio `migrador` monta la carpeta de contratos de solo lectura y define
`CONTRATO_API`. El contrato es obligatorio: si no se encuentra, la prueba falla; nunca se omite."""

import os
from functools import cache
from pathlib import Path
from typing import Any

import pytest
import yaml
from drf_spectacular.generators import SchemaGenerator

PREFIJO = "/api/v1"
METODOS = frozenset({"get", "post", "put", "patch", "delete"})
CONTRATO_EN_REPOSITORIO = (
    Path(__file__).resolve().parents[3]
    / "specs" / "001-gestion-grados-titulos" / "contracts" / "api-sistema.yaml"
)
# Rutas del núcleo de expedientes (F4) que deben estar implementadas.
NUCLEO = (
    "/expedientes", "/expedientes/{id}", "/expedientes/{id}/enviar",
    "/expedientes/{id}/documentos", "/documentos/{id}/archivo",
    "/documentos/{id}/reintentar-verificacion", "/expedientes/{id}/transiciones",
    "/expedientes/{id}/observaciones", "/observaciones/{id}/levantar",
    "/expedientes/{id}/decisiones", "/expedientes/{id}/historial",
    "/expedientes/{id}/auditoria", "/mesa-partes/pendientes", "/mesa-partes/recepciones",
)


def ruta_contrato() -> Path:
    return Path(os.environ.get("CONTRATO_API", CONTRATO_EN_REPOSITORIO))


@cache
def contrato() -> dict[str, Any]:
    ruta = ruta_contrato()
    if not ruta.is_file():
        pytest.fail(f"No se encontró el contrato en {ruta} (montarlo o definir CONTRATO_API).")
    with ruta.open(encoding="utf-8") as archivo:
        datos: dict[str, Any] = yaml.safe_load(archivo)
    return datos


@cache
def generado() -> dict[str, Any]:
    esquema: dict[str, Any] = SchemaGenerator().get_schema(request=None, public=True)
    return esquema


def operaciones(rutas: dict[str, Any], prefijo: str = "") -> dict[tuple[str, str], set[str]]:
    return {
        (ruta.removeprefix(prefijo), metodo): {str(c) for c in operacion.get("responses", {})}
        for ruta, metodos in rutas.items()
        for metodo, operacion in metodos.items()
        if metodo in METODOS
    }


def test_cada_operacion_implementada_esta_en_el_contrato_con_sus_respuestas() -> None:
    implementadas = operaciones(generado()["paths"], PREFIJO)
    documentadas = operaciones(contrato()["paths"])
    assert implementadas, "drf-spectacular no publicó ninguna operación"
    faltantes = sorted(set(implementadas) - set(documentadas))
    assert not faltantes, f"Operaciones implementadas que el contrato no describe: {faltantes}"
    distintas = {
        operacion: {"implementadas": sorted(codigos), "contrato": sorted(documentadas[operacion])}
        for operacion, codigos in implementadas.items()
        if codigos != documentadas[operacion]
    }
    assert not distintas, f"Códigos de respuesta distintos del contrato: {distintas}"


def test_las_rutas_del_nucleo_estan_implementadas_con_los_metodos_del_contrato() -> None:
    implementadas = operaciones(generado()["paths"], PREFIJO)
    documentadas = operaciones(contrato()["paths"])
    for ruta in NUCLEO:
        metodos = {m for r, m in documentadas if r == ruta}
        assert metodos, f"El contrato no describe {ruta}"
        assert metodos == {m for r, m in implementadas if r == ruta}, ruta


@pytest.mark.parametrize("codigo", ["400", "403", "404", "409"])
def test_codigos_de_error_del_nucleo_documentados_y_publicados(codigo: str) -> None:
    implementadas = operaciones(generado()["paths"], PREFIJO)
    documentadas = operaciones(contrato()["paths"])
    con_codigo = {op for op, codigos in documentadas.items() if op[0] in NUCLEO
                  and codigo in codigos}
    assert con_codigo, f"Ninguna ruta del núcleo documenta {codigo}"
    for operacion in con_codigo:
        assert codigo in implementadas[operacion], operacion


def test_los_errores_del_nucleo_usan_el_formato_problema() -> None:
    """Toda respuesta 4xx documentada en las rutas del núcleo describe un `Problema` (o su
    variante de validación), directamente o mediante una respuesta reutilizable."""
    datos = contrato()
    reutilizables = datos["components"]["responses"]

    def esquema(respuesta: dict[str, Any]) -> str:
        if "$ref" in respuesta:
            respuesta = reutilizables[respuesta["$ref"].rsplit("/", 1)[-1]]
        return str(respuesta["content"]["application/json"]["schema"]["$ref"])

    for ruta in NUCLEO:
        for metodo, operacion in datos["paths"][ruta].items():
            if metodo not in METODOS:
                continue
            for codigo, respuesta in operacion["responses"].items():
                if str(codigo).startswith("4"):
                    assert esquema(respuesta).endswith(("/Problema", "/ProblemaValidacion")), (
                        ruta, metodo, codigo
                    )
