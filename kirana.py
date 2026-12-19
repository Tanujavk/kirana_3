from django.apps import AppConfig


class KiranaConfig(AppConfig):
    name = 'kirana'
    default_auto_field = 'django.db.models.BigAutoField'

    def ready(self):
        import kmodels  # flat layout: models live in kmodels.py
        self.models_module = kmodels  # without this, syncdb skips the app
