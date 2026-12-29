"""Ghi cây tài sản và cây danh mục.

Thứ tự bắt buộc: khoá cây → đọc lại nút từ DB → kiểm tra → ghi. Treebeard dựng đường dẫn từ nút
đang có trong bộ nhớ; đọc nút trước khi khoá thì có thể ghi nhầm nhánh.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, ProtectedError, Value
from django.db.models.functions import Concat, Substr

from apps.core.chatter.services import delete_chatter, record_changes, snapshot
from apps.core.files import delete_files
from apps.core.locks import advisory_xact_lock

from .models import SEPARATOR, Asset, AssetCategory
from .scoping import sees_all_sites, visible_assets

if TYPE_CHECKING:
    from apps.accounts.models import User


EDITABLE_FIELDS = frozenset(
    {
        "name",
        "code",
        "extra_code",
        "category",
        "placement",
        "status",
        "importance",
        "serial",
        "model_name",
        "origin",
        "barcode",
        "managing_department",
        "location_code",
        "aisle",
        "row",
        "bin",
        "manufacturer",
        "supplier",
        "partner",
        "purchase_date",
        "manufactured_date",
        "in_service_date",
        "service_life_days",
        "depreciation_years",
        "warranty_start",
        "warranty_end",
        "calibration_cycle",
        "description",
        "note",
    }
)
RETIRE_INSTEAD = "Hãy đổi trạng thái sang “Ngừng sử dụng” thay vì xoá."


def lock_asset_tree() -> None:
    advisory_xact_lock("asset-tree")


def lock_category_tree() -> None:
    advisory_xact_lock("asset-category-tree")


def clean_name(name: str) -> str:
    name = name.strip()
    if not name:
        raise ValidationError("Nhập tên tài sản.")
    return name


def reread_asset(
    asset: Asset, by: User, message: str = "Tài sản không còn, hoặc nằm ngoài Site của bạn."
) -> Asset:
    """Đọc lại trong phạm vi của `by`. Gọi sau khi đã giữ khoá."""
    current = visible_assets(by).filter(pk=asset.pk).first()
    if current is None:
        raise ValidationError(message)
    return current


def lock_asset(pk: int, by: User) -> Asset:
    """Giữ khoá một tài sản khi sửa các bảng đi kèm nó. Không thấy thì ném `Asset.DoesNotExist`.

    Không cần khoá cả cây vì không đụng tới đường dẫn. Khoá trước, đọc sau: tài sản có thể vừa được
    chuyển sang Site khác.
    """
    Asset.objects.select_for_update().get(pk=pk)
    return visible_assets(by).get(pk=pk)


def replace_full_name(asset: Asset, old: str, new: str) -> None:
    """Đổi phần đầu `full_name` của cả nhánh. `asset` phải mang đường dẫn hiện tại."""
    Asset.objects.filter(path__startswith=asset.path).update(
        full_name=Concat(Value(new), Substr(F("full_name"), len(old) + 1))
    )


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
    current_parent = reread_asset(parent, by, "Tài sản cha không còn, hoặc nằm ngoài Site của bạn.")
    asset.full_name = f"{current_parent.full_name}{SEPARATOR}{asset.name}"
    Asset.objects.add_child(current_parent, instance=asset)
    return asset


@transaction.atomic
def rename_asset(asset: Asset, name: str, *, by: User) -> None:
    """Đổi tên và dựng lại `full_name` của cả nhánh."""
    name = clean_name(name)
    lock_asset_tree()
    current = reread_asset(asset, by)
    before = snapshot(current, ["name"])
    old_full_name = current.full_name
    new_full_name = old_full_name[: len(old_full_name) - len(current.name)] + name
    current.name = name
    current.updated_by = by
    current.save(update_fields=["name", "updated_by", "updated_at"])
    replace_full_name(current, old_full_name, new_full_name)
    record_changes(current, before, snapshot(current, ["name"]), by)
    asset.refresh_from_db()


@transaction.atomic
def update_asset(asset: Asset, *, by: User, **fields: Any) -> Asset:
    """Sửa các trường thường. Không ghi cả dòng: `path`, `numchild`, `full_name` có thể vừa đổi.

    Tài sản cha không nằm trong số này; đổi vị trí thì dùng `relocation.relocate`.
    """
    if forbidden := fields.keys() - EDITABLE_FIELDS:
        raise TypeError(f"Không sửa được qua update_asset: {', '.join(sorted(forbidden))}")
    lock_asset_tree()
    current = reread_asset(asset, by)
    if "name" in fields and clean_name(fields["name"]) != current.name:
        rename_asset(current, fields["name"], by=by)
    names = sorted(fields.keys() - {"name"})
    before = snapshot(current, names)
    for name in names:
        setattr(current, name, fields[name])
    current.asset_class = current.category.sys_code
    current.updated_by = by
    current.save(update_fields=[*names, "asset_class", "updated_by", "updated_at"])
    # Đọc lại để so cùng một cách viết: số 2 vừa nhập và số 2.00 trong DB là một.
    current.refresh_from_db()
    record_changes(current, before, snapshot(current, names), by)
    return current


@transaction.atomic
def delete_asset(asset: Asset, *, by: User) -> None:
    """Chỉ xoá được tài sản nhập nhầm: chưa có gì bên trong và chưa phiếu, yêu cầu, kế
    hoạch nào nhắc tới."""
    lock_asset_tree()
    # Chờ người đang ghi phiếu, ảnh, dòng con của tài sản này xong rồi mới kiểm.
    Asset.objects.select_for_update().filter(pk=asset.pk).first()
    current = reread_asset(asset, by)
    if not current.is_leaf():
        raise ValidationError(f"Còn tài sản khác nằm bên trong. {RETIRE_INSTEAD}")
    if current.work_orders.exists() or current.related_work_orders.exists():
        raise ValidationError(f"Đã có phiếu công việc gắn với tài sản này. {RETIRE_INSTEAD}")
    if current.repair_requests.exists() or current.related_repair_requests.exists():
        raise ValidationError(f"Đã có yêu cầu sửa chữa gắn với tài sản này. {RETIRE_INSTEAD}")
    if current.plans.exists() or current.related_plans.exists():
        raise ValidationError(f"Đã có kế hoạch bảo trì gắn với tài sản này. {RETIRE_INSTEAD}")
    if current.meters.exists():
        raise ValidationError(f"Đã có thông số gắn với tài sản này. {RETIRE_INSTEAD}")
    files = [name for image in current.images.all() for name in (image.file, image.thumbnail)]
    names = [str(file.name) for file in files] + delete_chatter(current)
    try:
        current.delete()
    except ProtectedError as error:
        raise ValidationError(
            f"Tài sản đang được dùng ở nơi khác, ví dụ là gốc của một Site. {RETIRE_INSTEAD}"
        ) from error
    transaction.on_commit(partial(delete_files, names), robust=True)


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
