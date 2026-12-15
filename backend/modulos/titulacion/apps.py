from django.apps import AppConfig


class TitulacionConfig(AppConfig):
    name = "modulos.titulacion"
    label = "titulacion"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from .infraestructura.registro import inscribir

        inscribir()
