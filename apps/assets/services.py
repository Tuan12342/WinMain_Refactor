"""Ghi cây tài sản và cây danh mục.

Thứ tự bắt buộc: khoá cây → đọc lại nút từ DB → kiểm tra → ghi. Treebeard dựng đường dẫn từ nút
đang có trong bộ nhớ; đọc nút trước khi khoá thì có thể ghi nhầm nhánh.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Value
from django.db.models.functions import Concat, Substr

from apps.core.chatter.services import record_changes, snapshot
from apps.core.locks import advisory_xact_lock

from .models import Asset, AssetCategory
from .scoping import sees_all_sites, visible_assets

if TYPE_CHECKING:
    from apps.accounts.models import User

SEPARATOR = " / "


def lock_asset_tree() -> None:
    advisory_xact_lock("asset-tree")


def lock_category_tree() -> None:
    advisory_xact_lock("asset-category-tree")


def clean_name(name: str) -> str:
    name = name.strip()
    if not name:
        raise ValidationError("Nhập tên tài sản.")
    return name


def reread_category(category: AssetCategory) -> AssetCategory:
    current: AssetCategory | None = AssetCategory.objects.filter(pk=category.pk).first()
    if current is None:
        raise ValidationError("Danh mục này vừa bị xoá ở phiên khác.")
    return current


@transaction.atomic
def create_asset(*, parent: Asset | None, by: User, **fields: Any) -> Asset:
    lock_asset_tree()
    asset = Asset(**fields, created_by=by, updated_by=by)
    asset.name = clean_name(asset.name)
    asset.asset_class = asset.category.sys_code
    asset.full_name = asset.name
    if parent is None:
        # Tài sản gốc không thuộc Site nào, người theo Site tạo xong sẽ không thấy nó.
        if not sees_all_sites(by):
            raise ValidationError("Chọn tài sản cha trong Site của bạn.")
        Asset.objects.add_root(instance=asset)
        return asset
    current_parent = visible_assets(by).filter(pk=parent.pk).first()
    if current_parent is None:
        raise ValidationError("Tài sản cha không còn, hoặc nằm ngoài Site của bạn.")
    asset.full_name = f"{current_parent.full_name}{SEPARATOR}{asset.name}"
    Asset.objects.add_child(current_parent, instance=asset)
    return asset


@transaction.atomic
def rename_asset(asset: Asset, name: str, *, by: User) -> None:
    """Đổi tên và dựng lại `full_name` của cả nhánh."""
    name = clean_name(name)
    lock_asset_tree()
    current = visible_assets(by).filter(pk=asset.pk).first()
    if current is None:
        raise ValidationError("Tài sản không còn, hoặc nằm ngoài Site của bạn.")
    before = snapshot(current, ["name"])
    old_full_name = current.full_name
    new_full_name = old_full_name[: len(old_full_name) - len(current.name)] + name
    current.name = name
    current.updated_by = by
    current.save(update_fields=["name", "updated_by", "updated_at"])
    Asset.objects.filter(path__startswith=current.path).update(
        full_name=Concat(Value(new_full_name), Substr(F("full_name"), len(old_full_name) + 1))
    )
    record_changes(current, before, snapshot(current, ["name"]), by)
    asset.refresh_from_db()


@transaction.atomic
def create_category(*, parent: AssetCategory, name: str, by: User) -> AssetCategory:
    lock_category_tree()
    current_parent = reread_category(parent)
    category = AssetCategory(
        name=name, sys_code=current_parent.sys_code, created_by=by, updated_by=by
    )
    AssetCategory.objects.add_child(current_parent, instance=category)
    return category


@transaction.atomic
def delete_category(category: AssetCategory) -> None:
    """Treebeard xoá luôn mục con, nên phải chặn khi còn mục con."""
    lock_category_tree()
    current = reread_category(category)
    if current.is_root():
        raise ValidationError("Ba danh mục gốc là của hệ thống, không xoá được.")
    if not current.is_leaf():
        raise ValidationError("Danh mục còn mục con. Xoá hoặc chuyển mục con trước.")
    current.delete()
