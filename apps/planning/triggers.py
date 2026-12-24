"""Sinh phiếu theo lần đọc thông số và theo sự kiện, chạy ngay trong transaction ghi chúng.

Lỗi của luật không được làm mất lần đọc: mỗi luật chạy trong một savepoint, lỗi thì ghi `failed`
để bộ định thời thử lại.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.assets.models import AssetEvent
from apps.assets.services import lock_asset_tree
from apps.meters.models import MeterReading
from apps.workorders.models import WorkOrder

from . import journal
from .builder import build_work_order
from .generation import blocked_reason, generation_enabled, lock_rule, open_order, project_note
from .log_models import MAX_ATTEMPTS
from .milestones import next_milestone
from .models import GenerationLog
from .rule_models import EventRule, MeterRule, TimeRule

RULE_GONE = "Luật đã tắt, đã xoá, hoặc kế hoạch không còn được duyệt."
SOURCE_GONE = "Lần đọc hoặc sự kiện đã bị xoá."


def evaluate_meter_rules(reading: MeterReading) -> list[WorkOrder]:
    """Gọi khi đang giữ khoá cây và khoá thông số. Chỉ xét luật trỏ tới đúng thông số này."""
    if not generation_enabled():
        return []
    rules = MeterRule.objects.generating().filter(meter=reading.meter_id).order_by("pk")
    exceeded = [rule for rule in rules if rule.exceeded(reading.value)]
    return [order for rule in exceeded if (order := run_rule(rule, reading))]


def evaluate_event_rules(event: AssetEvent) -> list[WorkOrder]:
    """Gọi khi vừa ghi một sự kiện mới và đang giữ khoá cây."""
    if not generation_enabled():
        return []
    rules = EventRule.objects.generating().filter(asset=event.asset_id, event_type=event.event_type)
    return [order for rule in rules.order_by("pk") if (order := run_rule(rule, event))]


def run_rule(rule: Any, source: Any) -> WorkOrder | None:
    try:
        with transaction.atomic():
            lock_asset_tree()
            current = lock_rule(type(rule), rule.pk)
            if current is None:
                journal.write(rule, source, journal.Result.SKIPPED, RULE_GONE)
                return None
            generate = _from_reading if rule.kind == "meter" else _from_event
            return generate(current, source)
    except Exception as error:
        journal.write_failure(rule, source, error)
        return None


def _from_reading(rule: MeterRule, reading: MeterReading) -> WorkOrder | None:
    if not rule.exceeded(reading.value):
        # Chỉ gặp khi thử lại: luật đã đổi, hoặc lần đọc đã được sửa.
        journal.write(rule, reading, journal.Result.SKIPPED, "Giá trị không còn chạm điều kiện.")
        return None
    if blocked := blocked_reason(rule):
        journal.write(rule, reading, journal.Result.SKIPPED, blocked)
        return None
    if waiting := open_order(rule):
        reason = f"Phiếu {waiting.code} của luật này chưa đóng."
        journal.write(rule, reading, journal.Result.SKIPPED, reason, waiting)
        return None
    every = rule.mode == MeterRule.Mode.EVERY
    order = build_work_order(
        rule.plan,
        rule,
        scheduled_for=timezone.now(),
        source_reading=reading,
        source_meter=rule.meter,
        meter_at_generation=reading.value,
        meter_frequency=rule.frequency if every else None,
    )
    if every and rule.next_value is not None and rule.frequency is not None:
        following = next_milestone(rule.next_value, rule.frequency, reading.value)
        covered = max(following - rule.frequency, reading.value)
        MeterRule.objects.filter(pk=rule.pk).update(next_value=following, counted_from=covered)
    note = project_note(order, rule)
    before = rule.counted_from
    journal.write(rule, reading, journal.Result.CREATED, note, order, counted_before=before)
    return order


def _from_event(rule: EventRule, event: AssetEvent) -> WorkOrder | None:
    if blocked := blocked_reason(rule):
        journal.write(rule, event, journal.Result.SKIPPED, blocked)
        return None
    order = build_work_order(rule.plan, rule, scheduled_for=timezone.now(), source_event=event)
    journal.write(rule, event, journal.Result.CREATED, project_note(order, rule), order)
    return order


def retry_failed(should_stop: Callable[[], bool] = lambda: False) -> int:
    """Thử lại các cặp (luật, nguồn) bị lỗi, mỗi cặp tối đa `MAX_ATTEMPTS` lần.

    Trả số phiếu sinh được.
    """
    if not generation_enabled():
        return 0
    rows = GenerationLog.objects.failing().order_by("pk")
    # Kỳ của luật thời gian do `run_time_rules` tự thử lại; ở đây chỉ dọn dòng của luật đã dừng.
    active = TimeRule.objects.generating().values("pk")
    journal.settle(rows.filter(kind="time").exclude(rule_id__in=active), RULE_GONE)
    created = 0
    pending = rows.exclude(kind="time").filter(attempts__lt=MAX_ATTEMPTS)
    for pk in list(pending.values_list("pk", flat=True)):
        if should_stop():
            break
        created += retry(pk) is not None
    return created


@transaction.atomic
def retry(pk: int) -> WorkOrder | None:
    """Thử lại một dòng của luật thông số hoặc sự kiện, không kể đã thử mấy lần."""
    # Khoá cây rồi mới đọc: xoá, sửa lần đọc cũng giữ khoá này.
    lock_asset_tree()
    mine = GenerationLog.objects.filter(pk=pk)
    row = mine.failing().select_related("reading", "event").first()
    if row is None:
        return None
    source = row.reading if row.kind == "meter" else row.event
    if source is None:
        journal.settle(mine, SOURCE_GONE)
        return None
    model: Any = MeterRule if row.kind == "meter" else EventRule
    rule = model.objects.filter(pk=row.rule_id).first()
    if rule is None:
        journal.settle(mine, RULE_GONE)
        return None
    return run_rule(rule, source)
