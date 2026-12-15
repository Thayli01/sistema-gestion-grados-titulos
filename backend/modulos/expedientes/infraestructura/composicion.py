"""Composición de los casos de uso de `expedientes` con sus adaptadores (T042, T043, T044).

Notificaciones: `CanalSistema` las guarda en la bandeja de cada destinatario (T048); los
responsables por rol se buscan con `ResponsablesPorRol` (FR-024). El reloj es `obtener_reloj()`:
en desarrollo respeta la fecha fijada con `fijar_fecha`, igual que `revisar_plazos`.
"""

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.compartido.infraestructura.almacen import crear_almacen
from modulos.compartido.infraestructura.fecha_fijada import obtener_reloj
from modulos.expedientes.aplicacion.casos_uso import CasoExpediente, Dependencias
from modulos.expedientes.aplicacion.registro import REGISTRO
from modulos.notificaciones.infraestructura.canales import CanalSistema
from modulos.notificaciones.infraestructura.destinatarios import ResponsablesPorRol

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
    reloj = obtener_reloj()
    return Dependencias(
        repositorio=RepositorioExpedientesOrm(),
        registro=REGISTRO,
        unidad_trabajo=UnidadTrabajoDjango(),
        auditor=AuditorPostgres(),
        reloj=reloj,
        canal=CanalSistema(),
        calendario=CalendarioCatalogos(),
        almacen=crear_almacen(),
        parametros=LectorParametrosCatalogos(),
        generador=GeneradorCodigoOrm(reloj),
        historial=LectorHistorialPostgres(),
        directorio=DirectorioUsuariosOrm(),
        responsables=ResponsablesPorRol(),
    )


def caso[Caso: CasoExpediente](clase: type[Caso]) -> Caso:
    return clase(dependencias())
