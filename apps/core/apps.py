from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class CoreConfig(AppConfig):
    name = "apps.core"
    verbose_name = "Dùng chung"

    def ready(self) -> None:
        # Mỗi app khai danh mục trong catalog_definitions.py; khai danh sách, ô tìm, nhập CSV và
        # đối tượng có trao đổi trong list_definitions.py.
        autodiscover_modules("catalog_definitions", "list_definitions")
