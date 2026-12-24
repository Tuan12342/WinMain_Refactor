"""Các bảng sửa tại chỗ trên form tài sản: vật tư, đối tác, sự kiện."""

from __future__ import annotations

from typing import Any

from django.urls import reverse

from apps.core.lines.section import LinePanel, LineSection
from apps.core.lists.definition import Column

from .line_forms import AssetEventForm, AssetPartForm, AssetPartnerForm
from .models import Asset

SECTIONS = {
    section.key: section
    for section in (
        LineSection(
            "parts",
            "Vật tư",
            "vật tư",
            AssetPartForm,
            (
                Column("part", "Vật tư"),
                Column("quantity", "SL", kind="money"),
                Column("price", "Giá", kind="money"),
                Column("uom", "ĐVT"),
                Column("installed_on", "Ngày lắp đặt", kind="date"),
            ),
            lambda lines: lines.select_related("part", "uom"),
            "part",
            ("uom", "price"),
        ),
        LineSection(
            "partners",
            "Đối tác kinh doanh",
            "đối tác",
            AssetPartnerForm,
            (
                Column("partner", "Đối tác"),
                Column("role_label", "Loại vai trò"),
                Column("part_number", "Part Number"),
            ),
            lambda lines: lines.select_related("partner"),
        ),
        LineSection(
            "events",
            "Sự kiện",
            "sự kiện",
            AssetEventForm,
            (
                Column("event_type", "Loại sự kiện"),
                Column("occurred_at", "Ngày phát sinh", kind="datetime"),
                Column("description", "Mô tả"),
            ),
            lambda lines: lines.select_related("event_type"),
        ),
    )
}


def may(user: Any, key: str, action: str) -> bool:
    """Sự kiện có quyền riêng, vì nhân viên bảo trì ghi được dù không sửa được tài sản."""
    if key == "events":
        return bool(user.has_perm(f"assets.{action}_assetevent"))
    return bool(user.has_perm("assets.change_asset"))


def make_panel(asset: Asset, key: str, user: Any, **options: Any) -> LinePanel:
    return LinePanel(
        SECTIONS[key],
        asset,
        reverse("assets:lines", args=[asset.pk, key]),
        may(user, key, "change"),
        may(user, key, "delete"),
        **options,
    )
