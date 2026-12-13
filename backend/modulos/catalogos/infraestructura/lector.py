"""Adaptador `LectorCatalogos` con el ORM de Django (T030)."""

from django.db.models import Model

from modulos.catalogos.aplicacion.puertos import Catalogo, Fila

from .modelos import DiaNoLaborable, EscuelaProfesional, Facultad, ParametroPlazo, TipoRequisito

MODELO_POR_CATALOGO: dict[Catalogo, type[Model]] = {
    Catalogo.FACULTADES: Facultad,
    Catalogo.ESCUELAS: EscuelaProfesional,
    Catalogo.REQUISITOS: TipoRequisito,
    Catalogo.PLAZOS: ParametroPlazo,
    Catalogo.DIAS_NO_LABORABLES: DiaNoLaborable,
}

CAMPOS: dict[Catalogo, tuple[str, ...]] = {
    Catalogo.FACULTADES: ("id", "codigo", "nombre", "activa"),
    Catalogo.ESCUELAS: (
        "id", "facultad_id", "codigo", "nombre", "permite_tesis_grupal", "activa",
    ),
    Catalogo.REQUISITOS: (
        "id", "procedimiento", "subproceso", "codigo", "descripcion", "articulo", "tipo_dato",
        "obligatorio", "escuela_id", "vigente",
    ),
    Catalogo.PLAZOS: (
        "id", "codigo", "descripcion", "articulo", "cantidad", "unidad", "escuela_id",
    ),
    Catalogo.DIAS_NO_LABORABLES: ("id", "fecha", "descripcion", "alcance"),
}


class LectorCatalogosOrm:
    def leer(self, catalogo: Catalogo) -> list[Fila]:
        modelo = MODELO_POR_CATALOGO[catalogo]
        return list(
            modelo._default_manager.order_by("pk").values(*CAMPOS[catalogo])  # type: ignore[attr-defined]
        )
