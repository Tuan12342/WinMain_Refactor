"""Lịch sử dừng máy sinh từ phiếu (FR-036). Mỗi phiếu một dòng, dùng lại khi đóng lại (KB-02)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import DowntimeHistory

if TYPE_CHECKING:
    from apps.accounts.models import User

    from .models import WorkOrder

REQUIRED = ("downtime_from", "downtime_to", "repair_time")


def missing_downtime_fields(wo: WorkOrder) -> list[str]:
    return [name for name in REQUIRED if getattr(wo, name) is None]


def check_downtime(wo: WorkOrder) -> None:
    if wo.records_downtime and missing_downtime_fields(wo):
        raise ValidationError(
            "Phiếu bật tự động liên kết lịch sử dừng máy nên cần đủ ngày bắt đầu, ngày kết thúc "
            "dừng máy và thời gian sửa."
        )


def record_downtime(wo: WorkOrder, *, by: User) -> None:
    """Gọi sau `check_downtime`, khi đang giữ khoá của phiếu."""
    values = {
        "downtime_from": wo.downtime_from,
        "downtime_to": wo.downtime_to,
        "repair_time": wo.repair_time,
        "cause": wo.cause,
        "solution": wo.solution,
        "assignee": wo.assignee,
        "is_void": False,
        "updated_by": by,
    }
    DowntimeHistory.objects.update_or_create(
        work_order=wo, defaults=values, create_defaults={**values, "created_by": by}
    )


def void_downtime(wo: WorkOrder, *, by: User) -> None:
    DowntimeHistory.objects.filter(work_order=wo, is_void=False).update(
        is_void=True, updated_by=by, updated_at=timezone.now()
    )


def sync_downtime_text(wo: WorkOrder, *, by: User) -> None:
    """Nguyên nhân, giải pháp sửa được cả khi phiếu đã đóng; lịch sử phải theo cùng."""
    DowntimeHistory.objects.filter(work_order=wo, is_void=False).update(
        cause=wo.cause, solution=wo.solution, updated_by=by, updated_at=timezone.now()
    )
