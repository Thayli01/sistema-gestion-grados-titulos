from django.apps import AppConfig


class CompartidoConfig(AppConfig):
    name = "modulos.compartido"
    label = "compartido"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from django.core import checks

        from .infraestructura.verificaciones import verificar_presupuesto_conexiones

        # Sin la etiqueta `database`, que Django solo ejecuta con `check --database`: el
        # presupuesto no consulta la base, se calcula con las variables de entorno.
        checks.register(verificar_presupuesto_conexiones)
