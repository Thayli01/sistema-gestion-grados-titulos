"""Composición de los casos de uso de `expedientes` con sus adaptadores (T042, T043, T044).

El canal de notificaciones es el de consola hasta la fase de integraciones (T048).
"""

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.compartido.infraestructura.almacen import crear_almacen
from modulos.compartido.infraestructura.reloj import RelojSistema
from modulos.expedientes.aplicacion.casos_uso import CasoExpediente, Dependencias
from modulos.expedientes.aplicacion.registro import REGISTRO
from modulos.notificaciones.infraestructura.canales import CanalConsola

from .repositorios import (
    CalendarioCatalogos,
    DirectorioUsuariosOrm,
    GeneradorCodigoOrm,
    LectorHistorialPostgres,
    LectorParametrosCatalogos,
    RepositorioExpedientesOrm,
    UnidadTrabajoDjango,
)


def dependencias() -> Dependencias:
    reloj = RelojSistema()
    return Dependencias(
        repositorio=RepositorioExpedientesOrm(),
        registro=REGISTRO,
        unidad_trabajo=UnidadTrabajoDjango(),
        auditor=AuditorPostgres(),
        reloj=reloj,
        canal=CanalConsola(),
        calendario=CalendarioCatalogos(),
        almacen=crear_almacen(),
        parametros=LectorParametrosCatalogos(),
        generador=GeneradorCodigoOrm(reloj),
        historial=LectorHistorialPostgres(),
        directorio=DirectorioUsuariosOrm(),
    )


def caso[Caso: CasoExpediente](clase: type[Caso]) -> Caso:
    return clase(dependencias())
