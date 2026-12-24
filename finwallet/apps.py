from django.apps import AppConfig

class FinwalletConfig(AppConfig):
    name = 'finwallet'
    def ready(self):
        import finwallet.signals

