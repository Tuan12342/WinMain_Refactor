"""Dữ liệu cho trang tài sản và các tab của nó."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from django.urls import reverse

from apps.core.stale import original_values

from .action_forms import ImageForm
from .lines import make_panel, may
from .models import Asset, AssetImage
from .scoping import visible_assets

# Tên tab trên URL → nhãn và các ô nhập nằm trong tab. Ô không kể ở đây nằm ở phần đầu trang.
TABS: dict[str, tuple[str, tuple[str, ...]]] = {
    "general": (
        "Tổng quát",
        (
            "serial",
            "model_name",
            "origin",
            "barcode",
            "managing_department",
            "location_code",
            "aisle",
            "row",
            "bin",
            "description",
            "note",
        ),
    ),
    "info": (
        "Thông tin chung",
        (
            "manufactured_date",
            "purchase_date",
            "in_service_date",
            "service_life_days",
            "depreciation_years",
            "calibration_cycle",
        ),
    ),
    "parts": ("Vật tư", ()),
    "events": ("Thông số/Sự kiện", ()),
    "warranty": ("Bảo hành", ("warranty_start", "warranty_end")),
    "partners": ("Nhà cung cấp – Đối tác", ("manufacturer", "supplier", "partner")),
    "employees": ("Nhân viên", ()),
    "documents": ("Tài liệu", ()),
    "history": ("Lịch sử", ()),
}
# Tab chỉ tải khi mở. Các tab có ô nhập của form chính phải có sẵn để lưu một lần.
LAZY_TABS = ("parts", "events", "employees", "documents", "history")


def detail_queryset(user: Any) -> QuerySet[Asset]:
    return visible_assets(user).select_related(
        "category",
        "status",
        "importance",
        "managing_department",
        "location_code",
        "manufacturer",
        "supplier",
        "partner",
    )


def detail_context(
    asset: Asset, form: Any, user: Any, tab: str, problems: list[str]
) -> dict[str, Any]:
    wrong = set(form.errors) if form is not None and form.is_bound else set()
    tabs = [
        {
            "key": key,
            "label": label,
            "fields": fields,
            "has_error": bool(wrong & set(fields)),
            "lazy_url": reverse("assets:tab", args=[asset.pk, key]) if key in LAZY_TABS else "",
        }
        for key, (label, fields) in TABS.items()
    ]
    in_error = [str(item["key"]) for item in tabs if item["has_error"]]
    if in_error and tab not in in_error:
        tab = in_error[0]
    parent = Asset.objects.get_parent(asset)
    seen = parent is not None and visible_assets(user).filter(pk=parent.pk).exists()
    list_url = reverse("core:list", args=["assets"])
    return {
        "asset": asset,
        "record": asset,
        "form": form,
        "problems": [*problems, *(form.non_field_errors() if wrong else [])],
        # Phiên bản mà form đã so, không phải bản vừa đọc lại: giữa hai lần đọc có thể có người lưu.
        "version": form.version if form is not None else "",
        "original": original_values(form),
        "tabs": tabs,
        "active_tab": tab if tab in TABS else "general",
        "back_url": list_url,
        "parent": parent if seen else None,
        "children_url": f"{list_url}?view=list&parent={asset.pk}",
        "can_delete": user.has_perm("assets.delete_asset"),
        "can_add": user.has_perm("assets.add_asset"),
        "panel": make_panel(asset, "partners", user),
        **gallery_context(asset, user),
    }


def gallery_context(
    asset: Asset, user: Any, problems: dict[int, str] | None = None
) -> dict[str, Any]:
    images = {image.slot: image for image in asset.images.all()}
    can_change = may(user, "images", "change")
    return {
        "asset": asset,
        "slots": [
            {
                "number": slot,
                "image": images.get(slot),
                "url": reverse("assets:image", args=[asset.pk, slot]),
                "form": ImageForm(slot) if can_change else None,
                "problem": (problems or {}).get(slot, ""),
            }
            for slot in AssetImage.SLOTS
            if can_change or slot in images
        ],
    }
