"""Bộ lọc sẵn của danh sách phiếu. Nguồn: reference-rules.md mục 4 và KB-12."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.db.models import Q

from apps.core.lists.dates import current_period, day_start
from apps.core.lists.definition import GroupKind, Preset

from .statuses import Status, backlog, current, finished, overdue, start_of_today, unfinished


def planned_in(kind: GroupKind) -> Q:
    start, end = current_period(kind)
    return Q(planned_start__gte=start, planned_start__lt=end)


def planned_today() -> Q:
    today = start_of_today()
    return Q(planned_start__gte=today, planned_start__lt=day_start((today + timedelta(1)).date()))


# Trạng thái chờ duyệt → quyền của người duyệt.
APPROVALS = {Status.CHECKED: "accounts.wo_open", Status.WAITING_CLOSE: "accounts.wo_close"}


def approves(user: Any) -> list[int]:
    return [status for status, permission in APPROVALS.items() if user.has_perm(permission)]


def awaiting(user: Any) -> Q:
    return Q(status__code__in=approves(user)) & current()


def named_or_nobody(user: Any) -> Q:
    """Phiếu chưa ghi người nghiệm thu cũng tính, nếu không thì không ai thấy nó."""
    return Q(approver=user.pk) | Q(approver__isnull=True)


PRESETS = {
    "mine": Preset("Của tôi", lambda user: Q(assignee__user=user.pk) & current()),
    "unfinished": Preset("Chưa hoàn thành", lambda user: unfinished() & current()),
    "finished": Preset("Đã hoàn thành", lambda user: finished()),
    "overdue": Preset("Quá hạn", lambda user: overdue()),
    "awaiting_me": Preset("Chờ tôi duyệt", lambda user: awaiting(user) & named_or_nobody(user)),
    "awaiting_all": Preset("Tất cả phiếu tôi được duyệt", lambda user: awaiting(user)),
    "backlog": Preset("Tồn từ web cũ", lambda user: backlog()),
    # Bảy bộ lọc của site cũ: bốn theo ngày bắt đầu dự kiến, ba theo loại luật đã sinh ra phiếu.
    "today": Preset("Công việc hàng ngày", lambda user: planned_today()),
    "week": Preset("Công việc trong tuần", lambda user: planned_in("week")),
    "month": Preset("Công việc trong tháng", lambda user: planned_in("month"), "start_month"),
    "year": Preset("Công việc trong năm", lambda user: planned_in("year"), "start_month"),
    "by_time": Preset(
        "Sinh theo luật thời gian", lambda user: Q(time_rule__isnull=False), "time_rule"
    ),
    "by_meter": Preset(
        "Sinh theo luật thông số", lambda user: Q(meter_rule__isnull=False), "meter_rule"
    ),
    "by_event": Preset(
        "Sinh theo luật sự kiện", lambda user: Q(event_rule__isnull=False), "event_rule"
    ),
}
