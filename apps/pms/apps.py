from django.apps import AppConfig

class PmsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.pms"

    def ready(self):
        from . import checks  # noqa: F401
