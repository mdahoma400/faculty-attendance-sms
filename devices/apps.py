from django.apps import AppConfig


class DevicesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "devices"
    verbose_name = "Biometric Devices"

    def ready(self):
        # Start the background polling scheduler once the app registry is
        # populated. Import is local to avoid AppRegistryNotReady errors.
        from services import scheduler
        scheduler.start()
