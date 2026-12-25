"""Một lượt của bộ định thời, và dấu hiệu để web biết nó còn chạy."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from django.utils import timezone

from .approval import Forecast, forecast
from .generation import RunResult, run_time_rules
from .models import SchedulerHeartbeat, TimeRule
from .triggers import retry_failed

SILENT_AFTER = timedelta(minutes=25)
"""Hơn hai chu kỳ 10 phút mà không có lượt nào xong thì coi là đã ngừng."""


def run_all(
    now: datetime, should_stop: Callable[[], bool] = lambda: False
) -> tuple[RunResult, int]:
    """Trả kết quả của luật thời gian và số phiếu sinh được khi thử lại."""
    result = run_time_rules(now, should_stop=should_stop)
    retried = retry_failed(should_stop)
    SchedulerHeartbeat.objects.update_or_create(
        pk=SchedulerHeartbeat.ONLY_ID, defaults={"beat_at": timezone.now()}
    )
    return result, retried


def pending(now: datetime) -> list[Forecast]:
    """Các phiếu mà lượt chạy lúc `now` sẽ sinh nếu tự sinh phiếu đang bật. Không ghi gì.

    Không xét công tắc: người dùng cần xem danh sách này trước khi bật nó.
    """
    rules = TimeRule.objects.generating().with_target().order_by("pk")
    found = [forecast(rule, now) for rule in rules]
    return [item for item in found if item.due is not None]


def silent_since(now: datetime) -> tuple[bool, datetime | None]:
    """(bộ định thời có im lặng quá lâu không, lượt gần nhất)."""
    last = SchedulerHeartbeat.objects.values_list("beat_at", flat=True).first()
    return last is None or now - last > SILENT_AFTER, last
