from __future__ import annotations

from apps.core.chatter.registry import register_chatter
from apps.core.imports.spec import ImportSpec, register_import
from apps.core.lists.lookups import Lookup, register_lookup

from . import asset_lists  # noqa: F401 (import để đăng ký các danh sách)
from .asset_forms import AssetImportForm
from .models import Asset, LocationCode, Project
from .scoping import visible_assets

register_chatter(Asset)

register_lookup(
    Lookup("assets", "assets.view_asset", visible_assets, ("code", "full_name")),
    Lookup("projects", "assets.view_project", Project.objects.visible_to, ("name",)),
    Lookup(
        "location-codes",
        "assets.view_locationcode",
        lambda user: LocationCode.objects.all(),
        ("code", "name"),
    ),
)

register_import(
    ImportSpec(
        key="assets",
        title="tài sản",
        permission="assets.add_asset",
        form_class=AssetImportForm,
        back_url_name="core:list",
        back_url_key="assets",
        note="Tài sản cha phải có sẵn trong hệ thống; nhập cây từng cấp một, cấp trên trước. "
        "Ở cột Tài sản cha, ghi mã hoặc tên đầy đủ (Cha / Con).",
    )
)
