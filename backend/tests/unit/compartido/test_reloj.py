"""Adaptadores del puerto Reloj (T025)."""

from datetime import UTC, datetime

from modulos.compartido.infraestructura.reloj import RelojFijable, RelojSistema


def test_reloj_sistema_devuelve_hora_con_zona() -> None:
    assert RelojSistema().ahora().tzinfo is not None


def test_reloj_fijable_usa_la_fecha_fijada() -> None:
    fijada = datetime(2027, 3, 15, 17, 0, tzinfo=UTC)
    assert RelojFijable(lambda: fijada).ahora() == fijada


def test_reloj_fijable_sin_fecha_usa_la_hora_real() -> None:
    antes = datetime.now(UTC)
    assert RelojFijable(lambda: None).ahora() >= antes


def test_reloj_fijable_consulta_la_fuente_en_cada_llamada() -> None:
    valores = iter([datetime(2027, 1, 1, tzinfo=UTC), datetime(2027, 2, 1, tzinfo=UTC)])
    reloj = RelojFijable(lambda: next(valores))
    assert reloj.ahora().month == 1
    assert reloj.ahora().month == 2  # no guarda el valor en memoria (research R19)
