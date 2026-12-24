from __future__ import annotations

from apps.core.crud.definition import CatalogDefinition, register

from .forms import AssetCategoryForm
from .models import AssetCategory, AssetStatus, ImportanceLevel, LocationCode
from .services import delete_category

ASSETS = "Tài sản"

register(
    CatalogDefinition(
        "asset-categories",
        AssetCategory,
        ASSETS,
        ("indented_name", "sys_code"),
        ("name",),
        AssetCategoryForm,
        search=("name",),
        delete=delete_category,
    ),
    CatalogDefinition(
        "asset-statuses",
        AssetStatus,
        ASSETS,
        columns=("code", "name", "description", "blocks_generation", "active"),
        fields=("code", "name", "description", "blocks_generation", "active"),
    ),
    CatalogDefinition("importance-levels", ImportanceLevel, ASSETS),
    CatalogDefinition("location-codes", LocationCode, ASSETS),
)
