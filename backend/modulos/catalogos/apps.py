from django.apps import AppConfig


class CatalogosConfig(AppConfig):
    name = "modulos.catalogos"
    label = "catalogos"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        """Invalidación de la caché de catálogos al modificarlos (T030; research R11)."""
        from django.db.models.signals import post_delete, post_migrate, post_save

        from .infraestructura.invalidacion import al_modificar, tras_migrar
        from .infraestructura.lector import MODELO_POR_CATALOGO

        for modelo in MODELO_POR_CATALOGO.values():
            uid = f"catalogos-cache-{modelo.__name__}"
            post_save.connect(al_modificar, sender=modelo, dispatch_uid=f"{uid}-guardar")
            post_delete.connect(al_modificar, sender=modelo, dispatch_uid=f"{uid}-borrar")
        post_migrate.connect(tras_migrar, sender=self, dispatch_uid="catalogos-cache-migrar")
