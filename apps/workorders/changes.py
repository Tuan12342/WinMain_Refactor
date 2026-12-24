"""Ghi phiếu từ form sửa, kèm nhật ký thay đổi."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from django.core.files.storage import default_storage
from django.db import transaction

from apps.assets.models import Asset, Site
from apps.core.chatter.services import log_event, record_changes, snapshot

from .downtime import sync_downtime_text
from .forms import WorkOrderForm
from .redaction import OTHER_SITE

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.planning.models import MaintenancePlan
    from apps.repair_requests.models import RepairRequest

    from .models import WorkOrder

# Hai trường này không ghi giá trị vào nhật ký: đường dẫn file không có nghĩa với người đọc, còn tên
# tài sản liên quan có thể thuộc Site mà người đọc nhật ký không được xem.
WITHOUT_VALUES = {"image", "related_assets", "clear_image"}


def sites_of(asset: Asset) -> set[int]:
    """Các Site chứa tài sản này."""
    roots = Site.objects.filter(root__isnull=False).values_list("pk", "root__path")
    return {pk for pk, path in roots if asset.path.startswith(str(path))}


def related_ids(record: WorkOrder | RepairRequest | MaintenancePlan) -> set[int]:
    return set(record.related_assets.values_list("pk", flat=True))


def log_related(
    record: WorkOrder | RepairRequest | MaintenancePlan, before: set[int], by: User
) -> None:
    """Chỉ ghi số lượng, vì tên tài sản có thể thuộc Site mà người đọc không được xem."""
    after = related_ids(record)
    if after != before:
        log_event(
            record,
            "related_assets",
            "Tài sản liên quan",
            f"{len(before)} tài sản",
            f"{len(after)} tài sản (thêm {len(after - before)}, bớt {len(before - after)})",
            by,
        )


class OrderEdit:
    """Chụp giá trị cũ trước khi form kiểm dữ liệu, vì lúc kiểm form đã ghi đè vào `instance`."""

    def __init__(self, order: WorkOrder, form: WorkOrderForm) -> None:
        self.order = order
        self.form = form
        self.logged = [name for name in form.fields if name not in WITHOUT_VALUES]
        self.before = snapshot(order, self.logged)
        self.image = order.image.name
        self.sites = sites_of(order.asset)
        self.related = related_ids(order)

    def save(self) -> None:
        """Gọi trong transaction đang giữ khoá phiếu, sau khi form đã hợp lệ."""
        if not self.form.has_changed():
            return
        by = self.form.user
        changed = set(self.form.changed_data)
        self.form.save()
        # Chỉ xét ô đã đổi: số 2 vừa nhập và số 2.00 đọc từ DB viết khác nhau nhưng bằng nhau.
        names = [name for name in self.logged if name in changed]
        if "asset" in changed and sites_of(self.order.asset) - self.sites:
            # Người ở Site mới không được đọc tên tài sản, dự án của Site cũ qua nhật ký.
            self.before |= {
                name: OTHER_SITE for name in ("asset", "project") if self.before.get(name)
            }
        record_changes(self.order, self.before, snapshot(self.order, names), by)
        if changed & {"cause", "solution"}:
            sync_downtime_text(self.order, by=by)
        if changed & {"image", "clear_image"}:
            if self.image:
                transaction.on_commit(partial(default_storage.delete, self.image), robust=True)
            log_event(
                self.order,
                "image",
                "Hình ảnh",
                "Có hình" if self.image else "",
                "Hình mới" if self.order.image else "",
                by,
            )
        log_related(self.order, self.related, by)
