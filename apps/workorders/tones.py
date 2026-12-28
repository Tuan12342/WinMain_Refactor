"""Màu dòng và câu nhắc hạn của phiếu. Nguồn: reference-rules.md mục 4."""

from __future__ import annotations

from django.utils import timezone

from apps.core.lists.definition import Tone
from apps.core.lists.table import CellNote

from .models import WorkOrder
from .statuses import FINISHED, Status, start_of_today

BACKLOG = "Tồn từ web cũ"


def in_backlog(work_order: WorkOrder) -> bool:
    """Phiếu tồn từ web cũ còn mở; khớp với `statuses.backlog`."""
    return work_order.is_backlog and work_order.status.code not in FINISHED


def tone(work_order: WorkOrder) -> Tone | None:
    code = work_order.status.code
    if in_backlog(work_order):
        return Tone("tone-backlog", BACKLOG)
    if code == Status.REQUESTED:
        return Tone("tone-requested")
    due = work_order.planned_end
    late = due is not None and due <= start_of_today()
    if code == Status.OPEN and work_order.generated_open and due is not None and not late:
        return Tone("tone-generated", "Tự sinh")
    if not late or code in FINISHED:
        return None
    if work_order.generated_open:
        return Tone("tone-overdue-generated", "Quá hạn, tự sinh")
    return Tone("tone-overdue", "Quá hạn")


def due_note(work_order: WorkOrder) -> CellNote | None:
    """`is_late` đúng với những phiếu trong tab Quá hạn (`statuses.overdue`), kể cả trạng thái 2."""
    if in_backlog(work_order):
        return CellNote(BACKLOG)
    due = work_order.planned_end
    if due is None or due > start_of_today() or work_order.status.code in FINISHED:
        return None
    # Hạn đúng 00:00 hôm nay đã là quá hạn, nên ít nhất là 1 ngày.
    days = max(1, (timezone.localdate() - timezone.localdate(due)).days)
    return CellNote(
        f"Quá hạn {days} ngày{', tự sinh' if work_order.generated_open else ''}", is_late=True
    )
