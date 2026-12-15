from django.apps import AppConfig


class BachillerConfig(AppConfig):
    name = "modulos.bachiller"
    label = "bachiller"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from .infraestructura.registro import inscribir

        inscribir()
