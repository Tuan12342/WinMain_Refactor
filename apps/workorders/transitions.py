"""Chuyển trạng thái phiếu và việc kèm theo. Bảng nằm ở `transition_table`."""

from __future__ import annotations

from decimal import Decimal
from functools import partial
from typing import TYPE_CHECKING

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalogs.models import WorkOrderStatus
from apps.core.chatter.services import record_changes, snapshot
from apps.planning.follow_ups import order_finished
from apps.repair_requests.services import sync_from_work_order

from .downtime import check_downtime, record_downtime, void_downtime
from .notifications import notify_after_commit
from .services import lock_work_order
from .statuses import FINISHED, Status
from .transition_table import TABLE, TRANSITIONS, Transition

if TYPE_CHECKING:
    from apps.accounts.models import User

    from .models import WorkOrder


def available(wo: WorkOrder, user: User) -> list[Transition]:
    """Các hành động `user` làm được ở trạng thái hiện tại."""
    return available_from(wo.status.code, user)


def available_from(source: int, user: User) -> list[Transition]:
    return [
        item for item in TABLE if source in item.sources and user.has_perm(item.permission(source))
    ]


def find_transition(source: int, target: int) -> Transition | None:
    """Mỗi cặp trạng thái có nhiều nhất một hành động nối chúng."""
    return next((t for t in TABLE if source in t.sources and t.target == target), None)


@transaction.atomic
def apply(wo: WorkOrder, key: str, *, by: User) -> WorkOrder:
    """Chuyển trạng thái. Trả bản phiếu đã khoá và đã ghi.

    ValidationError: trạng thái hiện tại không cho, hoặc thiếu dữ liệu.
    PermissionDenied: thiếu quyền.
    """
    transition = TRANSITIONS.get(key)
    if transition is None:
        raise ValidationError("Không có hành động này.")
    current = lock_work_order(wo.pk)
    source = current.status.code
    if source not in transition.sources:
        raise ValidationError(
            f"Phiếu đang ở trạng thái “{current.status}” nên không thực hiện được "
            f"“{transition.label}”."
        )
    if not by.has_perm(transition.permission(source)):
        raise PermissionDenied(f"Bạn không có quyền “{transition.label}”.")
    if transition.needs_actual_dates and not (current.actual_start and current.actual_end):
        raise ValidationError(
            "Nhập ngày bắt đầu thực tế và ngày kết thúc thực tế trước khi đóng phiếu."
        )
    if transition.target == Status.DONE:
        check_downtime(current)

    logged = ("status", "progress")
    before = snapshot(current, logged)
    leaves_closed = source in FINISHED and transition.target not in FINISHED
    current.status = WorkOrderStatus.objects.get(code=transition.target)
    if transition.target == Status.DONE:
        current.progress = Decimal("100.00")
    elif leaves_closed or transition.resets_progress:
        current.progress = Decimal("0.00")
    current.is_backlog = False
    current.updated_by = by
    current.save(update_fields=["status", "progress", "is_backlog", "updated_by", "updated_at"])
    if transition.target in FINISHED:
        on_closed(current, by=by)
    elif leaves_closed:
        on_leave_closed(current, by=by)
    record_changes(current, before, snapshot(current, logged), by)
    transaction.on_commit(partial(notify_after_commit, current.pk), robust=True)
    return current


def on_closed(wo: WorkOrder, *, by: User) -> None:
    """Phiếu vừa vào 7 hoặc 8. Chỉ phiếu hoàn thành mới có lịch sử dừng máy."""
    done = wo.status.code == Status.DONE
    if done and wo.records_downtime:
        record_downtime(wo, by=by)
    else:
        void_downtime(wo, by=by)
    sync_from_work_order(wo, by=by)
    order_finished(wo, (wo.actual_end if done else None) or timezone.now())


def on_leave_closed(wo: WorkOrder, *, by: User) -> None:
    """Phiếu vừa rời 7 hoặc 8."""
    void_downtime(wo, by=by)
    sync_from_work_order(wo, by=by)
