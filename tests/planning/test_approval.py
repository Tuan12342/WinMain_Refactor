"""Duyệt, huỷ duyệt, sửa lịch và xoá."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.catalogs.models import EventType
from apps.core.models import ChangeLog
from apps.planning.approval import approve_plan, preview_approval, unapprove_plan
from apps.planning.generation import run_time_rules
from apps.planning.models import MaintenancePlan, MeterRule, TimeRule
from apps.planning.services import delete_plan, delete_rule, rule_saved, rule_text

from .conftest import (
    Mill,
    at,
    event_rule,
    every_rule,
    make_plan,
    orders_of,
    read,
    starts,
    time_rule,
    when_rule,
)

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-040")]


def edit(
    rule: TimeRule | MeterRule, mill: Mill, now: datetime | None = None, **fields: Any
) -> bool:
    old = rule_text(rule)
    for name, value in fields.items():
        setattr(rule, name, value)
    rule.save()
    return rule_saved(rule, old=old, changed=fields, by=mill.boss, now=now)


def fresh(plan: MaintenancePlan) -> MaintenancePlan:
    return MaintenancePlan.objects.get(pk=plan.pk)


def test_preview_matches_what_approval_creates(mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    time_rule(plan, at(1), name="Tới lượt")
    time_rule(plan, at(1), name="Hết hạn", end_at=at(1) - timedelta(days=1))
    time_rule(plan, at(1), name="Tắt", active=False)
    shown = {item.rule.name: item for item in preview_approval(plan, at(10))}
    assert set(shown) == {"Tới lượt", "Hết hạn"}
    assert (shown["Tới lượt"].due, shown["Tới lượt"].next_due) == (at(8), at(15))
    assert shown["Hết hạn"].due is None
    assert orders_of(plan) == []
    result = approve_plan(plan, by=mill.boss, now=at(10))
    assert [order.planned_start for order in result.created] == [at(8)]
    assert (fresh(plan).approved, fresh(plan).approved_by) == (True, mill.boss)


def test_approval_needs_permission_rules_and_latest_version(mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    with pytest.raises(PermissionDenied):
        approve_plan(plan, by=mill.reader, now=at(1))
    with pytest.raises(ValidationError, match="chưa có luật"):
        approve_plan(plan, by=mill.boss, now=at(1))
    time_rule(plan, at(1))
    with pytest.raises(ValidationError, match="phiên khác"):
        approve_plan(plan, by=mill.boss, now=at(1), version="cũ")
    approve_plan(plan, by=mill.boss, now=at(1), version=plan.updated_at.isoformat())
    with pytest.raises(ValidationError, match="đã được duyệt"):
        approve_plan(plan, by=mill.boss, now=at(1))
    with pytest.raises(PermissionDenied):
        unapprove_plan(plan, by=mill.reader)


@pytest.mark.parametrize(
    ("fields", "revokes"),
    [
        ({"anchor_at": at(2)}, True),
        ({"frequency": 2}, True),
        ({"unit": "months"}, True),
        ({"periods_ahead": 1}, True),
        ({"end_at": at(30)}, True),
        ({"description": "Siết lại ốc"}, False),
        ({"name": "Tên mới"}, False),
        ({"active": False}, False),
        ({"active": False, "frequency": 3}, False),
    ],
)
def test_edit_schedule_unapproves_plan(mill: Mill, fields: dict[str, Any], revokes: bool) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1))
    assert edit(rule, mill, **fields) == revokes
    assert fresh(plan).approved != revokes
    assert ChangeLog.objects.filter(field="approved").exists() == revokes
    assert ChangeLog.objects.filter(field="rules").exists()


def test_switching_a_rule_back_on_needs_approval(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1), active=False)
    assert edit(rule, mill, active=True)


def test_new_rule_and_threshold_unapprove_plan(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = when_rule(plan, mill.meter, 100)
    assert rule_saved(rule, old="", changed=[], by=mill.boss)
    assert not fresh(plan).approved
    MaintenancePlan.objects.update(approved=True)
    rule = type(rule).objects.get(pk=rule.pk)
    old = rule_text(rule)
    rule.threshold = 200
    rule.save()
    assert rule_saved(rule, old=old, changed=["threshold"], by=mill.boss)


def test_reapproval_uses_new_schedule(mill: Mill) -> None:
    """Đổi từ tháng sang tuần: kỳ kế tiếp theo tuần, không mất kỳ và không sinh lại kỳ cũ."""
    plan = make_plan(mill, approved=False)
    rule = time_rule(plan, at(1), unit="months")
    approve_plan(plan, by=mill.boss, now=at(1))
    rule.refresh_from_db()
    assert rule.next_due == at(1, 1, 2027)
    edit(rule, mill, now=at(2), unit="weeks")
    assert run_time_rules(at(8)).created == []
    assert approve_plan(plan, by=mill.boss, now=at(3)).created == []
    for day in range(4, 23):
        run_time_rules(at(day))
    assert starts(plan) == [at(1), at(8), at(15), at(22)]


def test_reapproval_does_not_restart_a_floating_rule_from_its_anchor(mill: Mill) -> None:
    from .test_time_rules import finish

    plan = make_plan(mill, approved=False)
    rule = time_rule(plan, at(1), is_floating=True, generate_open=True)
    order = approve_plan(plan, by=mill.boss, now=at(1)).created[0]
    finish(order, "bypass", mill, actual_end=at(4))
    rule.refresh_from_db()
    # Phiếu huỷ thì tính từ lúc huỷ, không phải từ ngày kết thúc thực tế ghi trên phiếu.
    due = rule.next_due
    assert due is not None
    assert abs(due - timezone.now() - timedelta(days=7)) < timedelta(minutes=5)
    unapprove_plan(plan, by=mill.boss)
    assert approve_plan(plan, by=mill.boss, now=at(5)).created == []
    rule.refresh_from_db()
    assert rule.next_due == due


def test_unapprove_keeps_orders_and_stops_generation(mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    time_rule(plan, at(1))
    approve_plan(plan, by=mill.boss, now=at(1))
    unapprove_plan(plan, by=mill.boss)
    assert run_time_rules(at(20)).created == []
    assert len(orders_of(plan)) == 1


def test_delete_rule_keeps_work_orders(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1))
    run_time_rules(at(1))
    delete_rule(rule, by=mill.boss)
    order = orders_of(plan)[0]
    assert (order.time_rule, order.plan, order.scheduled_for) == (None, plan, at(1))
    assert fresh(plan).approved
    # Hai phiếu đều mất luật thì không vướng ràng buộc duy nhất của kỳ.
    again = time_rule(plan, at(1))
    run_time_rules(at(1))
    delete_rule(again, by=mill.boss)
    assert len(orders_of(plan)) == 2


def test_delete_plan_only_without_orders(mill: Mill) -> None:
    plan = make_plan(mill)
    time_rule(plan, at(1))
    kind = EventType.objects.create(name="Va đập")
    event_rule(plan, mill.machine, kind)
    run_time_rules(at(1))
    with pytest.raises(ValidationError, match="đã sinh phiếu"):
        delete_plan(plan, by=mill.boss)
    empty = make_plan(mill, name="Trống")
    time_rule(empty, at(1))
    delete_plan(empty, by=mill.boss)
    assert not MaintenancePlan.objects.filter(name="Trống").exists()


def test_new_start_value_resumes_after_the_last_order(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100)
    read(mill.meter, 420, mill.boss)
    old = rule_text(rule)
    rule.refresh_from_db()
    rule.frequency = 50
    rule.save()
    rule_saved(rule, old=old, changed=["frequency"], by=mill.boss)
    rule.refresh_from_db()
    assert rule.next_value == 450
