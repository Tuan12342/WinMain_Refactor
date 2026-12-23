from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class CoreConfig(AppConfig):
    name = "apps.core"
    verbose_name = "Dùng chung"

    def ready(self) -> None:
        # Mỗi app khai báo danh mục của mình trong catalog_definitions.py.
        autodiscover_modules("catalog_definitions")
