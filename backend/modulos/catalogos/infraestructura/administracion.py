"""Adaptador ORM de la administración de catálogos (T083; FR-029).

Valida cada campo con serializadores de DRF (tipos, opciones, cantidad ≥ 1) y convierte las
restricciones de unicidad de la base en 409 ELEMENTO_DUPLICADO. Guardar dispara la invalidación
de la caché del catálogo (`invalidacion.py`; research R11).
"""

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from django.db import IntegrityError, models, transaction
from rest_framework import serializers

from modulos.compartido.dominio.errores import Conflicto

from .modelos import DiaNoLaborable, EscuelaProfesional, Facultad, ParametroPlazo, TipoRequisito


def _id(valor: Any) -> str | None:
    return str(valor) if valor is not None else None


def _facultad(f: Facultad) -> dict[str, Any]:
    return {"id": str(f.pk), "codigo": f.codigo, "nombre": f.nombre, "activa": f.activa}


def _escuela(e: EscuelaProfesional) -> dict[str, Any]:
    return {
        "id": str(e.pk), "codigo": e.codigo, "nombre": e.nombre, "facultad": str(e.facultad_id),
        "activa": e.activa, "permite_tesis_grupal": e.permite_tesis_grupal,
    }


def _requisito(r: TipoRequisito) -> dict[str, Any]:
    return {
        "id": str(r.pk), "procedimiento": r.procedimiento, "subproceso": r.subproceso,
        "codigo": r.codigo, "descripcion": r.descripcion, "articulo": r.articulo,
        "tipo_dato": r.tipo_dato, "obligatorio": r.obligatorio, "escuela": _id(r.escuela_id),
        "vigente": r.vigente,
    }


def _plazo(p: ParametroPlazo) -> dict[str, Any]:
    return {
        "id": str(p.pk), "codigo": p.codigo, "descripcion": p.descripcion,
        "articulo": p.articulo, "cantidad": p.cantidad, "unidad": p.unidad,
        "escuela": _id(p.escuela_id),
    }


def _dia(d: DiaNoLaborable) -> dict[str, Any]:
    return {"id": str(d.pk), "fecha": d.fecha.isoformat(), "descripcion": d.descripcion,
            "alcance": d.alcance}


class _FacultadSerializer(serializers.ModelSerializer[Facultad]):
    class Meta:
        model = Facultad
        fields = ["codigo", "nombre", "activa"]
        extra_kwargs = {"codigo": {"validators": []}}  # duplicado: 409 desde la base


class _EscuelaSerializer(serializers.ModelSerializer[EscuelaProfesional]):
    class Meta:
        model = EscuelaProfesional
        fields = ["facultad", "codigo", "nombre", "permite_tesis_grupal", "activa"]
        extra_kwargs = {"codigo": {"validators": []}}


class _RequisitoSerializer(serializers.ModelSerializer[TipoRequisito]):
    class Meta:
        model = TipoRequisito
        fields = [
            "procedimiento", "subproceso", "codigo", "descripcion", "articulo", "tipo_dato",
            "obligatorio", "escuela", "vigente",
        ]
        # Unicidades parciales (general / por escuela): DRF las aplicaría sin su condición; las
        # resuelve la base (409 ELEMENTO_DUPLICADO).
        validators: list[Any] = []
        extra_kwargs = {"codigo": {"validators": []}}

    def validate(self, datos: dict[str, Any]) -> dict[str, Any]:
        procedimiento = datos.get(
            "procedimiento", self.instance.procedimiento if self.instance else ""
        )
        subproceso = datos.get("subproceso", self.instance.subproceso if self.instance else "")
        if subproceso and procedimiento != "TITULACION_TESIS":
            raise serializers.ValidationError(
                {"subproceso": ["El subproceso solo se usa en la titulación por tesis."]}
            )
        return datos


class _PlazoSerializer(serializers.ModelSerializer[ParametroPlazo]):
    class Meta:
        model = ParametroPlazo
        fields = ["codigo", "descripcion", "articulo", "cantidad", "unidad", "escuela"]
        validators: list[Any] = []
        extra_kwargs = {"codigo": {"validators": []}}


class _DiaSerializer(serializers.ModelSerializer[DiaNoLaborable]):
    class Meta:
        model = DiaNoLaborable
        fields = ["fecha", "descripcion", "alcance"]
        validators: list[Any] = []
        extra_kwargs = {"fecha": {"validators": []}}


Formato = Callable[[Any], dict[str, Any]]
Definicion = tuple[type[models.Model], type[serializers.ModelSerializer[Any]], Formato, list[str]]
DEFINICION: dict[str, Definicion] = {
    "facultades": (Facultad, _FacultadSerializer, _facultad, ["nombre", "id"]),
    "escuelas": (EscuelaProfesional, _EscuelaSerializer, _escuela, ["nombre", "id"]),
    "requisitos": (
        TipoRequisito, _RequisitoSerializer, _requisito,
        ["procedimiento", "subproceso", "codigo", "id"],
    ),
    "plazos": (ParametroPlazo, _PlazoSerializer, _plazo, ["codigo", "id"]),
    "dias-no-laborables": (DiaNoLaborable, _DiaSerializer, _dia, ["fecha"]),
}


def listar(catalogo: str) -> list[dict[str, Any]]:
    modelo, _serializador, formato, orden = DEFINICION[catalogo]
    return [formato(o) for o in modelo._default_manager.order_by(*orden)]


class RepositorioAdminCatalogosOrm:
    @contextmanager
    def transaccion(self) -> Iterator[None]:
        with transaction.atomic():
            yield

    def _objeto(self, catalogo: str, elemento_id: str) -> models.Model | None:
        modelo = DEFINICION[catalogo][0]
        if not str(elemento_id).isdigit():
            return None
        return modelo._default_manager.select_for_update().filter(pk=elemento_id).first()

    def obtener(self, catalogo: str, elemento_id: str) -> dict[str, Any] | None:
        objeto = self._objeto(catalogo, elemento_id)
        return DEFINICION[catalogo][2](objeto) if objeto is not None else None

    def _guardar(self, serializador: serializers.ModelSerializer[Any]) -> models.Model:
        serializador.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                return serializador.save()
        except IntegrityError:
            raise Conflicto(
                "Ya existe un elemento con ese código (o esa fecha) en este catálogo.",
                codigo="ELEMENTO_DUPLICADO",
            ) from None

    def crear(self, catalogo: str, datos: Mapping[str, Any]) -> dict[str, Any]:
        _modelo, clase, formato, _orden = DEFINICION[catalogo]
        return formato(self._guardar(clase(data=dict(datos))))

    def actualizar(
        self, catalogo: str, elemento_id: str, datos: Mapping[str, Any]
    ) -> dict[str, Any]:
        _modelo, clase, formato, _orden = DEFINICION[catalogo]
        objeto = self._objeto(catalogo, elemento_id)
        return formato(self._guardar(clase(objeto, data=dict(datos), partial=True)))

    def existe_plazo_general(self, codigo: str) -> bool:
        return ParametroPlazo.objects.filter(codigo=codigo, escuela__isnull=True).exists()
