"""Carga los datos ficticios de demostración (T052; Principio X).

    docker compose run --rm backend python manage.py cargar_demo

- Solo con ENTORNO=desarrollo: nunca deja datos de prueba en producción.
- La clave de todas las cuentas se lee de la variable de entorno DEMO_CLAVE_USUARIOS (T011); se
  valida con los validadores de Django y nunca se muestra ni se audita.
- Es idempotente: ejecutarlo de nuevo no duplica nada.
- No lee archivos externos. Cada historia de usuario lo amplía con sus datos.
"""

import os
from typing import Any

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from demo.datos_bachiller import crear_expedientes, crear_plazos, crear_requisitos
from demo.datos_plazos import crear_expedientes_plazos
from demo.datos_titulacion import (
    TESISTAS,
    crear_cuentas_titulacion,
    crear_plazos_titulacion,
    crear_requisitos_titulacion,
)
from demo.fabricas import (
    CUENTAS,
    DOMINIO,
    actualizar_textos_anteriores,
    crear_catalogo,
    crear_cuentas,
    crear_dias_no_laborables,
)
from modulos.auditoria.infraestructura.auditor import AuditorPostgres
from modulos.compartido.aplicacion.puertos import EventoAuditoria


class Command(BaseCommand):
    help = "Carga datos ficticios de demostración (solo en desarrollo)."

    def handle(self, *args: Any, **opciones: Any) -> None:
        if settings.ENTORNO != "desarrollo":
            raise CommandError("cargar_demo solo se ejecuta con ENTORNO=desarrollo.")
        clave = os.environ.get("DEMO_CLAVE_USUARIOS", "")
        if not clave:
            raise CommandError("Defina DEMO_CLAVE_USUARIOS en el archivo .env.")
        try:
            validate_password(clave)
        except ValidationError as error:
            raise CommandError(
                "DEMO_CLAVE_USUARIOS no es válida: " + " ".join(error.messages)
            ) from error

        with transaction.atomic():
            # Primero, los textos de cargas anteriores («Demo», «(demostración)»): así las
            # fábricas encuentran los registros por su clave y no crean duplicados.
            textos = actualizar_textos_anteriores()
            catalogo = crear_catalogo()
            dias = crear_dias_no_laborables()
            cuentas = crear_cuentas(catalogo, clave)
            # Art. 9: Sistemas cursó las asignaturas de idioma en su plan; Civil no, y exige la
            # certificación del INDI (Art. 10 i) en inglés según su reglamento (ficticio).
            requisitos = crear_requisitos(
                [
                    (catalogo.escuela_grupal, True, ""),
                    (catalogo.escuela_individual, False, "inglés"),
                ]
            )
            plazos = crear_plazos()
            expedientes = crear_expedientes(clave)
            expedientes += crear_expedientes_plazos(clave)
            cuentas += crear_cuentas_titulacion(catalogo, clave)
            requisitos += crear_requisitos_titulacion()
            plazos += crear_plazos_titulacion()
            AuditorPostgres().registrar(
                EventoAuditoria(
                    accion="DATOS_DEMO_CARGADOS",
                    entidad="Demo",
                    entidad_id="",
                    rol_activo="",
                    resumen={
                        "cuentas_creadas": cuentas,
                        "dias_no_laborables_creados": dias,
                        "requisitos_creados": requisitos,
                        "plazos_creados": plazos,
                        "expedientes_creados": expedientes,
                        "textos_actualizados": textos,
                    },
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Datos de demostración listos: {cuentas} cuentas nuevas, {dias} días no "
                f"laborables nuevos, {expedientes} expedientes de bachiller nuevos."
            )
        )
        self.stdout.write("Cuentas (DNI o correo; clave: DEMO_CLAVE_USUARIOS):")
        for cuenta in CUENTAS:
            roles = ", ".join(r.value for r in cuenta.roles)
            self.stdout.write(f"  {cuenta.dni}  {cuenta.usuario}@{DOMINIO}  {roles}")
        self.stdout.write("Titulación: tesistas " + ", ".join(t[0] for t in TESISTAS[:2])
                          + f" (con bachiller), {TESISTAS[2][0]} (sin bachiller); docentes "
                          "90000022 (jurado) y 90000023 (contratado, sin perfil de asesor); "
                          "90000006 es asesor y jurado.")
        self.stdout.write("Recibos de los tesistas en el servicio de pagos simulado: "
                          "REC-DEMO-<dni>-PT (proyecto), -RT (revisión de tesis), "
                          "-SU (sustentación) y -TI (título).")
        self.stdout.write("Plazos: 90000015 (Comisión, plazo vencido) y 90000016 (Comisión, por "
                          "vencer); las alertas las registra revisar_plazos cada hora.")
