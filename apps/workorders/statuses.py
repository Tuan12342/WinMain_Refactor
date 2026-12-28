"""Mã trạng thái phiếu và các nhóm trạng thái. Nguồn: reference-rules.md mục 2 và 4."""

from __future__ import annotations

from datetime import datetime
from enum import IntEnum

from django.db.models import Q
from django.utils import timezone


class Status(IntEnum):
    """Bằng `WorkOrderStatus.code`, tức id ở site cũ. Không có 5."""

    OPEN = 1
    REQUESTED = 2
    PAUSED = 3
    DRAFT = 4
    IN_PROGRESS = 6
    DONE = 7
    CANCELLED = 8
    WAITING_CLOSE = 9
    WAITING_PARTS = 10
    WAITING_REASSIGN = 11
    REASSIGNED = 12
    REASSIGN_REFUSED = 13
    CLOSE_REFUSED = 14
    CHECKED = 15
    WAITING_CLOSE_CHECK = 16


FINISHED = frozenset({Status.DONE, Status.CANCELLED})


def start_of_today() -> datetime:
    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)


def finished() -> Q:
    return Q(status__code__in=FINISHED)


def unfinished() -> Q:
    return ~finished()


def backlog() -> Q:
    """Phiếu tồn từ web cũ, có danh sách riêng (KB-12)."""
    return Q(is_backlog=True) & unfinished()


def current() -> Q:
    """Phiếu của các danh sách việc thường ngày. Báo cáo và sinh phiếu không dùng điều kiện này."""
    return Q(is_backlog=False)


def overdue() -> Q:
    return unfinished() & current() & Q(planned_end__lte=start_of_today())
