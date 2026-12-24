"""Tính kỳ của luật thời gian. Thuần tính toán, không đụng DB."""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db.models import TextChoices
from django.utils import timezone


class Interval(TextChoices):
    MINUTES = "minutes", "Phút"
    HOURS = "hours", "Giờ"
    DAYS = "days", "Ngày"
    WEEKS = "weeks", "Tuần"
    MONTHS = "months", "Tháng"
    YEARS = "years", "Năm"


STEPS = {
    Interval.MINUTES: timedelta(minutes=1),
    Interval.HOURS: timedelta(hours=1),
    Interval.DAYS: timedelta(days=1),
    Interval.WEEKS: timedelta(weeks=1),
}
MONTHS = {Interval.MONTHS: 1, Interval.YEARS: 12}


@dataclass(frozen=True)
class TimeRuleData:
    anchor_at: datetime
    frequency: int
    unit: Interval
    periods_ahead: int = 0
    end_at: datetime | None = None
    is_floating: bool = False
    next_due: datetime | None = None
    last_scheduled_for: datetime | None = None
    """Trống nghĩa là luật chưa từng sinh phiếu."""


@dataclass(frozen=True)
class GenerationDecision:
    due: datetime | None
    """Kỳ cần sinh phiếu ngay; None là lượt này không sinh."""
    next_due: datetime | None
    """Kỳ kế tiếp sau lượt này; None là luật đã hết hạn."""
    skipped: int = 0
    """Số kỳ đã trôi qua mà không sinh phiếu, vì chỉ sinh cho kỳ gần nhất."""


def nth_due(anchor: datetime, frequency: int, unit: Interval, n: int) -> datetime:
    """Kỳ thứ `n`, tính thẳng từ mốc gốc: mốc 31/01 theo tháng ra 28/02 rồi 31/03."""
    if unit in STEPS:
        return anchor + STEPS[unit] * frequency * n
    # Cộng tháng theo lịch Việt Nam, không theo UTC: 01/03 01:00 ở đây còn là 28/02 bên UTC.
    local = timezone.localtime(anchor)
    years, month = divmod(local.month - 1 + MONTHS[unit] * frequency * n, 12)
    year = local.year + years
    day = min(local.day, monthrange(year, month + 1)[1])
    return local.replace(year=year, month=month + 1, day=day)


def latest_index(rule: TimeRuleData, moment: datetime) -> int:
    """Kỳ cuối cùng không sau `moment`; số âm khi `moment` còn trước mốc gốc."""
    if rule.unit in STEPS:
        return (moment - rule.anchor_at) // (STEPS[rule.unit] * rule.frequency)
    here, there = timezone.localtime(rule.anchor_at), timezone.localtime(moment)
    months = (there.year - here.year) * 12 + there.month - here.month
    n = months // (MONTHS[rule.unit] * rule.frequency)
    return n if period(rule, n) <= moment else n - 1


def period(rule: TimeRuleData, n: int) -> datetime:
    return nth_due(rule.anchor_at, rule.frequency, rule.unit, n)


def within(rule: TimeRuleData, due: datetime) -> datetime | None:
    """`due` nếu luật còn hạn ở kỳ đó."""
    return due if rule.end_at is None or due <= rule.end_at else None


def due_to_generate(rule: TimeRuleData, now: datetime) -> GenerationDecision:
    """Mỗi lượt tối đa một phiếu. Nơi gọi tự kiểm kế hoạch đã duyệt và luật đang bật."""
    if rule.last_scheduled_for is None:
        return _first(rule, now)
    if rule.next_due is None:
        return GenerationDecision(None, None)
    if rule.is_floating:
        # Kỳ của luật động tính từ lúc làm xong phiếu trước, nên không nằm trên lưới của mốc gốc.
        opens_at = nth_due(rule.next_due, rule.frequency, rule.unit, -rule.periods_ahead)
        due = within(rule, rule.next_due)
        if due is None or now < opens_at:
            return GenerationDecision(None, due)
        following = nth_due(rule.next_due, rule.frequency, rule.unit, 1)
        return GenerationDecision(due, within(rule, following))
    first = latest_index(rule, rule.next_due)
    if within(rule, period(rule, first)) is None:
        return GenerationDecision(None, None)
    if now < period(rule, first - rule.periods_ahead):
        return GenerationDecision(None, period(rule, first))
    # Chỉ kỳ đã tới hạn mới coi là lỡ. Kỳ sinh trước cho tương lai thì lần lượt mỗi lượt một phiếu.
    limit = now if rule.end_at is None else min(now, rule.end_at)
    chosen = max(first, latest_index(rule, limit))
    return GenerationDecision(
        period(rule, chosen), within(rule, period(rule, chosen + 1)), chosen - first
    )


def _first(rule: TimeRuleData, now: datetime) -> GenerationDecision:
    """Duyệt lần đầu thì sinh ngay, kể cả khi giờ bắt đầu vừa qua."""
    n = max(0, latest_index(rule, now))
    due = within(rule, period(rule, n))
    return GenerationDecision(due, due and within(rule, period(rule, n + 1)))


def restart(
    rule: TimeRuleData, now: datetime, finished_at: datetime | None = None
) -> datetime | None:
    """`next_due` khi duyệt lại luật đã từng sinh: kỳ đầu tiên theo lịch mới, sau kỳ đã sinh gần
    nhất và không trước hiện tại.

    `finished_at`: lúc xong phiếu trước của luật động; lịch của nó tính từ đó, không theo mốc gốc.
    """
    if rule.is_floating and finished_at is not None:
        return within(rule, max(now, nth_due(finished_at, rule.frequency, rule.unit, 1)))
    n = max(0, latest_index(rule, now))
    if period(rule, n) < now:
        n += 1
    if rule.last_scheduled_for is not None and period(rule, n) <= rule.last_scheduled_for:
        n = latest_index(rule, rule.last_scheduled_for) + 1
    return within(rule, period(rule, n))


def after_finish(rule: TimeRuleData, finished_at: datetime) -> datetime | None:
    """`next_due` của luật động khi phiếu trước vừa xong, bị huỷ hoặc bị xoá."""
    return within(rule, nth_due(finished_at, rule.frequency, rule.unit, 1))
