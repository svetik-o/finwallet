from django.apps import AppConfig



class RecipesConfig(AppConfig):
    name = 'recipes'

    def ready(self):# ready = "готов" — срабатывает автоматически при запуске Django
        import recipes.signals  # Подключаем наш файл с сигналами, чтобы Django начал за ними следить
