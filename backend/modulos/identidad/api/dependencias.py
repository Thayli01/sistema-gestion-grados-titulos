"""Composición de los casos de uso de `identidad` con sus adaptadores (T035)."""

from django.http import HttpRequest

from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.identidad.aplicacion.casos_uso import _CasoSesion
from modulos.identidad.infraestructura.sesion import (
    RepositorioAsignacionesOrm,
    SesionDjango,
    VerificadorCredencialesDjango,
)


def caso[Caso: _CasoSesion](clase: type[Caso], request: HttpRequest) -> Caso:
    return clase(
        VerificadorCredencialesDjango(),
        RepositorioAsignacionesOrm(),
        SesionDjango(request),
        AuditorPostgres(),
    )
