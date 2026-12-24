"""Bảng tính kỳ, không cần DB."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import pytest
from django.utils import timezone

from apps.planning.schedule import (
    GenerationDecision,
    Interval,
    TimeRuleData,
    after_finish,
    due_to_generate,
    nth_due,
    restart,
)

pytestmark = pytest.mark.fr("FR-041")


def at(day: int, month: int = 12, year: int = 2026, hour: int = 8, minute: int = 0) -> datetime:
    return timezone.make_aware(datetime(year, month, day, hour, minute))


def rule(anchor: datetime, unit: Interval = Interval.WEEKS, **fields: Any) -> TimeRuleData:
    return TimeRuleData(anchor, fields.pop("frequency", 1), unit, **fields)


def run(data: TimeRuleData, now: datetime) -> tuple[TimeRuleData, GenerationDecision]:
    """Một lượt của bộ định thời: trả luật sau khi ghi."""
    found = due_to_generate(data, now)
    last = found.due or data.last_scheduled_for
    return replace(data, next_due=found.next_due, last_scheduled_for=last), found


@pytest.mark.fr("FR-042")
def test_weekly_periods_open_seven_days_early() -> None:
    data = rule(at(1), periods_ahead=1, next_due=at(8), last_scheduled_for=at(1))
    created = []
    now = at(1, hour=9)
    while now < at(23):
        data, found = run(data, now)
        if found.due:
            created.append((timezone.localtime(now).day, timezone.localtime(found.due).day))
        now += timedelta(minutes=10)
    assert created == [(1, 8), (8, 15), (15, 22), (22, 29)]
    assert data.next_due == at(5, 1, 2027)


def test_monthly_from_31st() -> None:
    dues = [nth_due(at(31, 1), 1, Interval.MONTHS, n) for n in range(4)]
    assert dues == [at(31, 1), at(28, 2), at(31, 3), at(30, 4)]


def test_leap_year() -> None:
    anchor = at(29, 2, 2028)
    assert nth_due(anchor, 1, Interval.YEARS, 1) == at(28, 2, 2029)
    assert nth_due(anchor, 1, Interval.YEARS, 4) == at(29, 2, 2032)


def test_month_is_counted_on_the_local_calendar() -> None:
    """01/03 01:00 ở Việt Nam vẫn là 28/02 theo UTC."""
    assert nth_due(at(1, 3, hour=1), 1, Interval.MONTHS, 1) == at(1, 4, hour=1)


@pytest.mark.parametrize("unit", list(Interval))
def test_every_unit_moves_forward_and_back(unit: Interval) -> None:
    assert nth_due(at(15), 2, unit, -1) < at(15) < nth_due(at(15), 2, unit, 1)
    data = rule(at(15), unit, frequency=2, last_scheduled_for=at(15), next_due=at(15))
    third = nth_due(at(15), 2, unit, 3)
    assert due_to_generate(data, third) == GenerationDecision(third, nth_due(at(15), 2, unit, 4), 3)


def test_first_run_takes_latest_period_or_anchor() -> None:
    assert due_to_generate(rule(at(1)), at(1, minute=2)).due == at(1)
    assert due_to_generate(rule(at(1)), at(20)).due == at(15)
    assert due_to_generate(rule(at(1)), at(20)).skipped == 0
    assert due_to_generate(rule(at(29)), at(20)).due == at(29)


def test_end_date_stops() -> None:
    ended = rule(at(1), end_at=at(10))
    assert due_to_generate(ended, at(20)) == GenerationDecision(None, None)
    data, found = run(rule(at(1), end_at=at(10)), at(1))
    assert found == GenerationDecision(at(1), at(8))
    data, found = run(data, at(8))
    assert found == GenerationDecision(at(8), None)
    assert run(data, at(30))[1] == GenerationDecision(None, None)


def test_end_date_is_inclusive() -> None:
    data = rule(at(1), end_at=at(8), next_due=at(8), last_scheduled_for=at(1))
    assert due_to_generate(data, at(8)).due == at(8)


def test_missed_periods_create_one() -> None:
    data = rule(at(1), next_due=at(8), last_scheduled_for=at(1))
    assert due_to_generate(data, at(23)) == GenerationDecision(at(22), at(29), 2)
    # Hết hạn trong lúc hệ thống ngừng: vẫn sinh cho kỳ cuối cùng còn hạn.
    assert due_to_generate(replace(data, end_at=at(16)), at(23)) == GenerationDecision(
        at(15), None, 1
    )


def test_periods_ahead_are_not_counted_as_missed() -> None:
    data = rule(at(1), periods_ahead=2, next_due=at(8), last_scheduled_for=at(1))
    created = []
    for _ in range(4):
        data, found = run(data, at(1, hour=9))
        created.append((found.due, found.skipped))
    assert created == [(at(8), 0), (at(15), 0), (None, 0), (None, 0)]


def test_not_due_yet() -> None:
    data = rule(at(1), next_due=at(8), last_scheduled_for=at(1))
    assert due_to_generate(data, at(8) - timedelta(minutes=1)) == GenerationDecision(None, at(8))


def test_restart_follows_new_schedule() -> None:
    changed = rule(at(1), last_scheduled_for=at(1))
    assert restart(changed, at(10)) == at(15)
    assert restart(changed, at(15)) == at(15)
    assert restart(replace(changed, last_scheduled_for=at(22)), at(10)) == at(29)
    assert restart(replace(changed, anchor_at=at(30)), at(10)) == at(30)
    assert restart(replace(changed, end_at=at(12)), at(10)) is None


def test_floating_counts_from_finish() -> None:
    data = rule(at(1), is_floating=True, last_scheduled_for=at(1))
    assert after_finish(data, at(4, hour=15)) == at(11, hour=15)
    data = replace(data, next_due=at(11, hour=15))
    assert due_to_generate(data, at(11)).due is None
    # Trễ nhiều kỳ vẫn giữ đúng hạn tính từ lần làm trước.
    assert due_to_generate(data, at(30)).due == at(11, hour=15)
    early = replace(data, periods_ahead=1)
    assert due_to_generate(early, at(4, hour=15)).due == at(11, hour=15)
