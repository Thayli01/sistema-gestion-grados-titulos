"""La titulación usa el reloj del sistema (`obtener_reloj`): la fecha fijada con `fijar_fecha` solo
rige con ENTORNO=desarrollo; en cualquier otro entorno, la hora real del servidor."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from modulos.compartido.infraestructura.fecha_fijada import guardar_fecha_fijada
from modulos.compartido.infraestructura.modelos import FechaFijada
from modulos.titulacion.api import vistas
from modulos.titulacion.aplicacion import casos_uso as cu

pytestmark = pytest.mark.django_db
FIJADA = datetime(2027, 1, 4, 17, 0, tzinfo=UTC)


def test_en_desarrollo_la_titulacion_usa_la_fecha_fijada(settings: Any) -> None:
    settings.ENTORNO = "desarrollo"
    guardar_fecha_fijada(FIJADA)
    assert vistas._caso_sustentacion(cu.CalificarSustentacion).ahora() == FIJADA
    guardar_fecha_fijada(None)
    real = vistas._caso_sustentacion(cu.CalificarSustentacion).ahora()
    assert abs(real - datetime.now(UTC)) < timedelta(minutes=1)


@pytest.mark.parametrize("entorno", ["produccion", "pruebas"])
def test_fuera_de_desarrollo_rige_la_hora_real(settings: Any, entorno: str) -> None:
    # Aunque quedara una fila de fecha fijada en la base, fuera de desarrollo se ignora.
    FechaFijada.objects.create(id=1, fecha_hora=FIJADA)
    settings.ENTORNO = entorno
    ahora = vistas._caso_sustentacion(cu.CalificarSustentacion).ahora()
    assert abs(ahora - datetime.now(UTC)) < timedelta(minutes=1)
    with pytest.raises(PermissionError):
        guardar_fecha_fijada(FIJADA)
