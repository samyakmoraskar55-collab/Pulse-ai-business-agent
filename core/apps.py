from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        # Python 3.14+ compatibility patch for Django's template BaseContext.__copy__
        try:
            import django.template.context as d_context

            def _patched_base_context_copy(self):
                duplicate = object.__new__(self.__class__)
                duplicate.__dict__.update(self.__dict__)
                duplicate.dicts = self.dicts[:]
                return duplicate

            d_context.BaseContext.__copy__ = _patched_base_context_copy
        except Exception:
            pass
