"""Khoảng thời gian theo giờ Việt Nam. Tuần theo ISO: bắt đầu thứ Hai."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.utils import timezone

from .definition import GroupKind


def day_start(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time.min))


def parse_day(text: str) -> date | None:
    try:
        day = date.fromisoformat(text)
    except ValueError:
        return None
    # Ngoài khoảng này thì cộng trừ ngày hoặc đổi múi giờ sẽ tràn số.
    return day if 1900 <= day.year <= 2200 else None


def period_start(kind: GroupKind, day: date) -> date:
    if kind == "day":
        return day
    if kind == "week":
        return day - timedelta(days=day.weekday())
    if kind == "month":
        return day.replace(day=1)
    return day.replace(month=1, day=1)


def next_period(kind: GroupKind, start: date) -> date:
    if kind == "day":
        return start + timedelta(days=1)
    if kind == "week":
        return start + timedelta(days=7)
    if kind == "month":
        return (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return start.replace(year=start.year + 1)


def period_label(kind: GroupKind, start: date) -> str:
    if kind == "day":
        return f"{start:%d-%m-%Y}"
    if kind == "week":
        year, week, _ = start.isocalendar()
        return f"Tuần {week:02}/{year}"
    if kind == "month":
        return f"Tháng {start:%m/%Y}"
    return f"Năm {start.year}"


def current_period(kind: GroupKind) -> tuple[datetime, datetime]:
    start = period_start(kind, timezone.localdate())
    return day_start(start), day_start(next_period(kind, start))
