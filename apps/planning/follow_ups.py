"""Phiếu vừa kết thúc, hoặc lần đọc đã sinh phiếu vừa được sửa: tính lại lần sinh kế tiếp trong
cùng transaction."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

from django.utils import timezone

from apps.workorders.statuses import Status

from .milestones import first_milestone, reschedule
from .models import GenerationLog, MeterRule, TimeRule
from .schedule import after_finish, latest_index, period

if TYPE_CHECKING:
    from apps.meters.models import MeterReading
    from apps.workorders.models import WorkOrder


def order_finished(order: WorkOrder, finished_at: datetime) -> None:
    """Gọi khi đang giữ khoá của phiếu. `finished_at`: ngày kết thúc thực tế, hoặc lúc huỷ, xoá."""
    if order.time_rule_id is not None:
        _restart_time_rule(order, order.time_rule_id, finished_at)
    if order.meter_rule_id is not None:
        _restart_meter_rule(order, order.meter_rule_id)


def _restart_time_rule(order: WorkOrder, pk: int, finished_at: datetime) -> None:
    rule = TimeRule.objects.select_for_update().filter(pk=pk).first()
    # Đóng lại một phiếu cũ thì không kéo lịch lùi về trước phiếu mới hơn.
    if rule is None or rule.work_orders.filter(pk__gt=order.pk).exists():
        return
    # Luật tĩnh cũng ghi lại, để sau này đổi sang lịch động thì biết tính từ đâu.
    TimeRule.objects.filter(pk=pk).update(finished_at=finished_at)
    if not rule.is_floating:
        if order.status.code != Status.DONE:
            _release_period(rule, order)
        return
    due = after_finish(rule.data, finished_at)
    # Làm xong sớm có thể rơi đúng vào kỳ đã có phiếu; mỗi kỳ chỉ được một phiếu.
    while due is not None and rule.work_orders.filter(scheduled_for=due).exists():
        due += timedelta(minutes=1)
    # Sửa lịch lúc phiếu còn mở có thể đã đưa luật về như chưa sinh; phiếu xong thì tính từ nó.
    last = rule.last_scheduled_for or finished_at
    TimeRule.objects.filter(pk=pk).update(next_due=due, last_scheduled_for=last)


def _release_period(rule: TimeRule, order: WorkOrder) -> None:
    """Huỷ hoặc xoá phiếu của ngày bắt đầu gõ nhầm, sau khi ngày đó đã sửa: kỳ nhầm thôi giữ chỗ.

    Kỳ nằm trên lịch hiện tại thì không phải nhầm: huỷ phiếu là bỏ kỳ đó.
    """
    last, now = rule.last_scheduled_for, timezone.now()
    if last is None or last != order.scheduled_for or last <= now:
        return
    if period(rule.data, latest_index(rule.data, last)) != last:
        reschedule(rule, {"anchor_at"}, now, without=order)


def _restart_meter_rule(order: WorkOrder, pk: int) -> None:
    rule = (
        MeterRule.objects.select_for_update()
        .filter(pk=pk, is_floating=True, mode=MeterRule.Mode.EVERY)
        # Luật đã chuyển sang thông số khác thì số trên phiếu cũ không nói gì về thông số mới.
        .filter(meter=order.source_meter_id)
        .first()
    )
    if rule is None or rule.work_orders.filter(pk__gt=order.pk).exists():
        return
    done_at = order.meter_when_done
    if done_at is None:
        done_at = rule.meter.last_value
    if done_at is not None:
        _count_from(rule, done_at)


def reading_corrected(
    reading: MeterReading, old: Decimal, value: Decimal | None, previous: Decimal | None
) -> None:
    """Gõ nhầm 99.999 thay vì 9.999 đẩy mốc đi rất xa; sửa hoặc xoá lần đọc thì đưa mốc về.

    Gọi trước khi xoá lần đọc. `value`: giá trị đúng, trống khi xoá. `previous`: của lần đọc trước.
    """
    rules = MeterRule.objects.select_for_update().filter(
        meter=reading.meter_id, mode=MeterRule.Mode.EVERY
    )
    # Lịch động tính từ lúc làm xong, mà lúc đó có thể đã lấy đúng giá trị gõ nhầm này.
    for rule in rules.filter(is_floating=True, counted_from=old).order_by("pk"):
        newest = rule.work_orders.order_by("-pk").first()
        if newest is None or newest.meter_when_done != old:
            _count_from(rule, previous if value is None else value)
    created = GenerationLog.objects.filter(kind="meter", result=GenerationLog.Result.CREATED)
    for log in created.filter(reading=reading).order_by("rule_id"):
        fixed = rules.filter(pk=log.rule_id, is_floating=False).first()
        if fixed is None or created.filter(rule_id=log.rule_id, pk__gt=log.pk).exists():
            continue
        # Trở về trước lần đọc này rồi xét lại với giá trị đúng.
        fixed.counted_from = log.counted_before
        due = first_milestone(fixed)
        if value is not None and due is not None and value >= due - fixed.alarm_diff:
            fixed.counted_from = max(due, value)
        _count_from(fixed, fixed.counted_from)


def _count_from(rule: MeterRule, value: Decimal | None) -> None:
    rule.counted_from = value
    rule.next_value = first_milestone(rule)
    rule.save(update_fields=["counted_from", "next_value"])
