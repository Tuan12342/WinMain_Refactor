"""Đổi vị trí một tài sản cùng cả nhánh bên dưới (FR-014)."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.core.chatter.services import log_event, record_changes, snapshot
from apps.planning.relocation import release_plan_projects
from apps.workorders.services import release_projects

from .models import SEPARATOR, Asset, LocationCode, LocationHistory
from .services import lock_asset_tree, replace_full_name, reread_asset

if TYPE_CHECKING:
    from apps.accounts.models import Employee, User


@transaction.atomic
def relocate(
    asset: Asset,
    *,
    target: Asset,
    location_code: LocationCode | None,
    moved_at: datetime,
    responsible: Employee | None,
    reason: str,
    by: User,
) -> LocationHistory:
    """Chuyển `asset` vào trong `target`. Site và quyền xem đi theo vì được tính từ cây."""
    lock_asset_tree()
    current = reread_asset(asset, by)
    destination = reread_asset(target, by, "Vị trí đích không còn, hoặc nằm ngoài Site của bạn.")
    if destination.path.startswith(current.path):
        raise ValidationError("Vị trí đích là chính tài sản này hoặc nằm bên trong nó.")
    source: Asset | None = Asset.objects.get_parent(current)
    stays = source is not None and source.pk == destination.pk
    if stays and location_code == current.location_code:
        raise ValidationError("Tài sản đang ở đúng vị trí này. Chọn vị trí hoặc mã khác.")

    history = LocationHistory(
        asset=current,
        from_asset=source,
        to_asset=destination,
        from_name=source.full_name if source else "",
        to_name=destination.full_name,
        from_code=current.location_code,
        to_code=location_code,
        responsible=responsible,
        moved_at=moved_at,
        reason=reason.strip(),
        asset_count=branch_size(current),
        created_by=by,
        updated_by=by,
    )
    before = snapshot(current, ["location_code"])
    if not stays:
        # Trước khi ghi cây: người đang giữ khoá phiếu có thể chờ dòng tài sản này.
        release_projects(current, destination, by=by)
        release_plan_projects(current, destination, by=by)
        old_full_name = current.full_name
        Asset.objects.move(current, destination, "last-child")
        current = Asset.objects.get(pk=current.pk)
        replace_full_name(
            current, old_full_name, f"{destination.full_name}{SEPARATOR}{current.name}"
        )
        # Không ghi tên vị trí: người ở Site mới đọc được nhật ký, tên của Site cũ sẽ bị lộ.
        log_event(current, "location", "Vị trí", "", "Đã đổi, xem tab Lịch sử", by)
    current.location_code = location_code
    current.updated_by = by
    current.save(update_fields=["location_code", "updated_by", "updated_at"])
    history.save()
    record_changes(current, before, snapshot(current, ["location_code"]), by)
    asset.refresh_from_db()
    return history


def branch_size(asset: Asset) -> int:
    """Số tài sản của nhánh, kể cả chính nó."""
    return int(Asset.objects.filter(path__startswith=asset.path).count())
