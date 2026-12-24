"""Kỳ và mốc kế tiếp của luật sau khi luật, phiếu hoặc lần đọc của nó thay đổi.

Lịch chỉ tính lại khi chính luật đó đổi lịch. Duyệt lại kế hoạch không đụng tới lịch, nên luật không
bị sửa mà tới kỳ trong lúc chờ duyệt vẫn sinh một phiếu cho kỳ gần nhất.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db.models import Max

from apps.workorders.statuses import Status

from .rule_models import MeterRule, TimeRule
from .schedule import nth_due, restart

if TYPE_CHECKING:
    from apps.workorders.models import WorkOrder

TIMING = {"anchor_at", "frequency", "unit", "is_floating", "active"}
MILESTONE = {"meter", "mode", "frequency", "start_at", "is_floating"}


def reschedule(
    rule: TimeRule, changed: Iterable[str], now: datetime, without: WorkOrder | None = None
) -> None:
    """Tính lại `next_due` sau khi sửa luật. Luật chưa từng sinh phiếu thì chờ lần duyệt đầu.

    `without`: phiếu sắp bị xoá, coi như không còn.
    """
    names = set(changed)
    expired = rule.next_due is None and "end_at" in names
    if rule.last_scheduled_for is None or not (names & TIMING or expired):
        return
    data = replace(rule.data, last_scheduled_for=last_valid_period(rule, names, now, without))
    if data.last_scheduled_for is None:
        rule.last_scheduled_for = rule.next_due = None
    else:
        rule.last_scheduled_for = data.last_scheduled_for
        rule.next_due = restart(data, now, rule.finished_at)
    rule.save(update_fields=["last_scheduled_for", "next_due"])


def last_valid_period(
    rule: TimeRule, changed: set[str], now: datetime, without: WorkOrder | None
) -> datetime | None:
    """Kỳ đã sinh gần nhất còn giữ chỗ theo lịch mới; trống thì luật chạy lại như lần đầu.

    Gõ nhầm năm hay đơn vị thì kỳ sinh nhầm nằm rất xa. Giữ nó lại thì luật đứng im tới ngày đó, dù
    phiếu nhầm đã xoá hay còn.
    """
    last = rule.last_scheduled_for
    horizon = nth_due(now, rule.frequency, rule.data.unit, rule.periods_ahead + 1)
    valid = rule.work_orders.exclude(status__code=Status.CANCELLED)
    if without is not None:
        valid = valid.exclude(pk=without.pk)
    dropped = "anchor_at" in changed and not valid.filter(scheduled_for=last).exists()
    if last is None or last <= now or not (last > horizon or dropped):
        return last
    found: datetime | None = valid.filter(scheduled_for__lte=horizon).aggregate(
        last=Max("scheduled_for")
    )["last"]
    return found


def reset_milestone(rule: MeterRule, changed: Iterable[str]) -> None:
    """Tính lại `next_value` sau khi thêm luật (`changed` gồm mọi ô) hoặc sửa luật."""
    names = set(changed)
    if not names & MILESTONE:
        return
    if "meter" in names:
        rule.counted_from = None
    rule.next_value = first_milestone(rule)
    rule.save(update_fields=["counted_from", "next_value"])


def first_milestone(rule: MeterRule) -> Decimal | None:
    """Mốc đầu tiên của luật `mỗi`, sau giá trị đã tính tới (`counted_from`)."""
    if rule.mode != MeterRule.Mode.EVERY or rule.start_at is None or rule.frequency is None:
        return None
    start: Decimal = rule.start_at
    used: Decimal | None = rule.counted_from
    if used is None:
        return start
    if rule.is_floating:
        following: Decimal = used + rule.frequency
        return following
    return start if used < start else next_milestone(start, rule.frequency, used)


def next_milestone(milestone: Decimal, frequency: Decimal, value: Decimal) -> Decimal:
    """Mốc đầu tiên lớn hơn `value`, và luôn sau mốc vừa dùng."""
    steps = (value - milestone) // frequency if value >= milestone else Decimal(0)
    return milestone + (steps + 1) * frequency
