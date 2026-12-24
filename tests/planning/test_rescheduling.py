"""Sửa luật, sửa lần đọc, xoá phiếu nhầm: lịch không mất kỳ, không trùng, không đứng im."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.meters.services import delete_reading, record_reading, update_meter, update_reading
from apps.planning.approval import approve_plan
from apps.planning.generation import run_time_rules
from apps.planning.models import GenerationLog, MeterRule
from apps.planning.rule_forms import TimeRuleForm
from apps.workorders.removal import delete_work_order
from tests.factories import make_meter

from .conftest import Mill, at, every_rule, make_plan, orders_of, read, starts, time_rule
from .test_approval import edit, fresh
from .test_time_rules import finish
from .test_triggers import close

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-041")]


def milestone(rule: MeterRule) -> Any:
    rule.refresh_from_db()
    return rule.next_value


def test_impossible_rule_does_not_stop_the_others(mill: Mill) -> None:
    plan = make_plan(mill)
    far = {"frequency": 365, "unit": "years", "periods_ahead": 7}
    bad = time_rule(plan, at(1), name="Nhầm", last_scheduled_for=at(1), next_due=at(2), **far)
    time_rule(plan, at(1))
    result = run_time_rules(at(1))
    assert [order.name for order in result.created] == ["Kiểm tra tuần"]
    assert len(result.failures) == 1
    assert GenerationLog.objects.get(rule_id=bad.pk).result == "failed"


@pytest.mark.parametrize(
    ("fields", "wrong"),
    [
        ({"unit": "years", "frequency": 365, "periods_ahead": 7}, "frequency"),
        ({"unit": "months", "frequency": 1000, "periods_ahead": 0}, "frequency"),
        ({"anchor_at": "0026-12-01T08:00"}, "anchor_at"),
        ({"unit": "years", "frequency": 10, "periods_ahead": 1}, ""),
    ],
)
def test_form_refuses_absurd_schedules(mill: Mill, fields: dict[str, Any], wrong: str) -> None:
    data = {"name": "A", "anchor_at": "2026-12-01T08:00", "frequency": 1, "periods_ahead": 0}
    form = TimeRuleForm(data | fields, user=mill.boss, plan=make_plan(mill))
    assert set(form.errors) - {"unit"} == ({wrong} if wrong else set())


def test_meter_with_rules_keeps_its_asset_and_unit(mill: Mill) -> None:
    every_rule(make_plan(mill), mill.meter, 100, 100)
    other = make_meter(mill.machine, "Độ rung", "mm/s")
    for fields in ({"asset": mill.site.root}, {"uom": other.uom}):
        with pytest.raises(ValidationError, match="Đang có luật"):
            update_meter(mill.meter, by=mill.boss, **fields)
    update_meter(mill.meter, by=mill.boss, name="Tên khác")


def test_untouched_rule_keeps_the_period_missed_while_waiting(mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    monthly = time_rule(plan, at(1), name="Tháng", unit="months")
    yearly = time_rule(plan, at(10, 1, 2026), name="Năm", unit="years")
    approve_plan(plan, by=mill.boss, now=at(1))
    monthly.refresh_from_db()
    assert edit(monthly, mill, now=at(9, 1, 2027), frequency=2)
    assert run_time_rules(at(10, 1, 2027)).created == []
    created = approve_plan(plan, by=mill.boss, now=at(11, 1, 2027)).created
    assert [(order.name, order.planned_start) for order in created] == [("Năm", at(10, 1, 2027))]
    yearly.refresh_from_db()
    assert yearly.next_due == at(10, 1, 2028)


def test_wrong_start_date_can_be_corrected(mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    rule = time_rule(plan, at(28, 12, 2027))
    (wrong,) = approve_plan(plan, by=mill.boss, now=at(24)).created
    delete_work_order(wrong, by=mill.boss)
    rule.refresh_from_db()
    assert edit(rule, mill, now=at(24), anchor_at=at(28))
    approve_plan(plan, by=mill.boss, now=at(24))
    assert starts(plan) == [at(28)]
    run_time_rules(at(4, 1, 2027))
    assert starts(plan) == [at(28), at(4, 1, 2027)]


def test_wrong_start_date_corrected_before_its_order_is_deleted(mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    rule = time_rule(plan, at(24, 12, 2027))
    (wrong,) = approve_plan(plan, by=mill.boss, now=at(24)).created
    rule.refresh_from_db()
    edit(rule, mill, now=at(24), anchor_at=at(28))
    delete_work_order(wrong, by=mill.boss)
    approve_plan(plan, by=mill.boss, now=at(24))
    run_time_rules(at(4, 1, 2027))
    assert starts(plan) == [at(28), at(4, 1, 2027)]


def test_wrong_unit_can_be_corrected(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(24), unit="years", periods_ahead=1)
    for _ in range(2):
        run_time_rules(at(24))
    assert starts(plan) == [at(24), at(24, 12, 2027)]
    delete_work_order(orders_of(plan)[-1], by=mill.boss)
    rule.refresh_from_db()
    edit(rule, mill, now=at(24), unit="weeks")
    rule.refresh_from_db()
    assert rule.next_due == at(31)


def test_cancelled_past_order_still_holds_its_period(mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    rule = time_rule(plan, at(1))
    (order,) = approve_plan(plan, by=mill.boss, now=at(1)).created
    delete_work_order(order, by=mill.boss)
    rule.refresh_from_db()
    edit(rule, mill, now=at(2), anchor_at=at(1) + timedelta(hours=1))
    assert approve_plan(plan, by=mill.boss, now=at(2)).created == []
    rule.refresh_from_db()
    assert rule.next_due == at(8) + timedelta(hours=1)


def test_finishing_the_wrong_order_restarts_a_floating_rule(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(24, 12, 2027), is_floating=True, generate_open=True)
    (wrong,) = run_time_rules(at(24)).created
    rule.refresh_from_db()
    edit(rule, mill, now=at(24), anchor_at=at(28))
    close(wrong, mill)
    rule.refresh_from_db()
    assert rule.finished_at is not None
    assert rule.next_due == rule.finished_at + timedelta(days=7)
    assert rule.last_scheduled_for is not None


def test_floating_edit_counts_from_the_last_finish(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1), is_floating=True, generate_open=True)
    order = run_time_rules(at(1)).created[0]
    delete_work_order(order, by=mill.boss)
    rule.refresh_from_db()
    assert rule.finished_at is not None
    assert edit(rule, mill, now=at(1), frequency=2)
    rule.refresh_from_db()
    assert rule.next_due == rule.finished_at + timedelta(days=14)


@pytest.mark.parametrize("delete_order", [False, True])
@pytest.mark.parametrize("delete", [False, True])
def test_typo_in_a_reading_does_not_silence_the_rule(
    mill: Mill, delete: bool, delete_order: bool
) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 250, 250)
    read(mill.meter, 200, mill.boss)
    typo = read(mill.meter, 99999, mill.boss)
    assert milestone(rule) == 100000
    if delete_order:
        delete_work_order(orders_of(plan)[0], by=mill.boss)
    if delete:
        delete_reading(typo, by=mill.boss)
    else:
        update_reading(typo, value=Decimal(210), read_at=typo.read_at, notes="", by=mill.boss)
    assert milestone(rule) == 250


def test_correcting_an_older_reading_changes_nothing(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, generate_open=True)
    first = read(mill.meter, 105, mill.boss)
    close(orders_of(plan)[0], mill)
    read(mill.meter, 205, mill.boss)
    delete_reading(first, by=mill.boss)
    assert milestone(rule) == 300


def test_early_warning_order_is_not_repeated_after_an_edit(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, alarm_diff=10, generate_open=True)
    read(mill.meter, 92, mill.boss)
    close(orders_of(plan)[0], mill)
    rule.refresh_from_db()
    assert edit(rule, mill, frequency=Decimal(50))
    assert milestone(rule) == 150
    plan = fresh(plan)
    approve_plan(plan, by=mill.boss, now=at(5))
    read(mill.meter, 95, mill.boss)
    assert len(orders_of(plan)) == 1


def test_floating_milestone_survives_an_edit(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, is_floating=True, generate_open=True)
    read(mill.meter, 105, mill.boss)
    close(orders_of(plan)[0], mill, meter_when_done=Decimal(130))
    rule.refresh_from_db()
    edit(rule, mill, frequency=Decimal(50))
    assert milestone(rule) == 180
    other = make_meter(mill.machine, "Bơm")
    edit(rule, mill, meter=other)
    assert milestone(rule) == 100, "thông số khác thì đếm lại từ đầu"


def test_old_meter_does_not_move_the_new_milestone(mill: Mill) -> None:
    """Luật chuyển từ thông số A sang B khi phiếu của A còn mở."""
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, is_floating=True, generate_open=True)
    old = read(mill.meter, 9000, mill.boss)
    rule.refresh_from_db()
    edit(rule, mill, meter=make_meter(mill.machine, "Bơm"))
    assert milestone(rule) == 100
    update_reading(old, value=Decimal(9001), read_at=old.read_at, notes="", by=mill.boss)
    assert milestone(rule) == 100
    delete_reading(old, by=mill.boss)
    assert milestone(rule) == 100
    close(orders_of(plan)[0], mill, meter_when_done=Decimal(9130))
    assert milestone(rule) == 100


@pytest.mark.parametrize(
    ("value", "expected"), [(295, 300), (296, 300), (305, 400), (192, 300), (180, 200)]
)
def test_corrected_reading_gives_the_milestone_of_a_fresh_one(
    mill: Mill, value: int, expected: int
) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, alarm_diff=10, generate_open=True)
    read(mill.meter, 100, mill.boss)
    close(orders_of(plan)[0], mill)
    read(mill.meter, 150, mill.boss)
    fired = read(mill.meter, 295, mill.boss)
    assert milestone(rule) == 300
    update_reading(fired, value=Decimal(value), read_at=fired.read_at, notes="Sửa", by=mill.boss)
    assert milestone(rule) == expected


@pytest.mark.parametrize("delete", [False, True])
def test_floating_typo_corrected_after_its_order_is_cancelled(mill: Mill, delete: bool) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 250, 250, is_floating=True, generate_open=True)
    read(mill.meter, 200, mill.boss)
    typo = read(mill.meter, 99999, mill.boss)
    finish(orders_of(plan)[0], "bypass", mill)
    assert milestone(rule) == 100249
    if delete:
        delete_reading(typo, by=mill.boss)
        assert milestone(rule) == 450
    else:
        update_reading(typo, value=Decimal(260), read_at=typo.read_at, notes="", by=mill.boss)
        assert milestone(rule) == 510


def test_typed_finish_value_survives_a_correction(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, is_floating=True, generate_open=True)
    fired = read(mill.meter, 130, mill.boss)
    close(orders_of(plan)[0], mill, meter_when_done=Decimal(130))
    delete_reading(fired, by=mill.boss)
    assert milestone(rule) == 230


def test_deleted_typo_keeps_the_milestone_that_had_no_order(mill: Mill) -> None:
    """File CSV chỉ xét lần đọc cuối, nên 205 chưa sinh phiếu cho mốc 200."""
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, generate_open=True)
    read(mill.meter, 100, mill.boss)
    close(orders_of(plan)[0], mill)
    moment = timezone.now()
    record_reading(
        mill.meter, value=Decimal(205), read_at=moment, notes="", by=mill.boss, runs_rules=False
    )
    typo = read(mill.meter, 99999, mill.boss)
    delete_reading(typo, by=mill.boss)
    assert milestone(rule) == 200


@pytest.mark.parametrize("cancel", [False, True])
def test_near_wrong_date_is_released_with_its_order(mill: Mill, cancel: bool) -> None:
    """Luật năm: kỳ nhầm nằm trong tầm một kỳ nên lúc sửa ngày vẫn giữ chỗ, tới khi bỏ phiếu."""
    now = timezone.now()
    plan = make_plan(mill, approved=False)
    rule = time_rule(plan, now + timedelta(days=300), unit="years", generate_open=True)
    (wrong,) = approve_plan(plan, by=mill.boss, now=now).created
    rule.refresh_from_db()
    right = now + timedelta(days=4)
    edit(rule, mill, now=now, anchor_at=right)
    if cancel:
        finish(wrong, "bypass", mill)
    else:
        delete_work_order(wrong, by=mill.boss)
    (order,) = approve_plan(plan, by=mill.boss, now=now).created
    assert order.scheduled_for == right


def test_cancelling_a_real_future_period_does_not_repeat_it(mill: Mill) -> None:
    now = timezone.now()
    plan = make_plan(mill)
    time_rule(plan, now + timedelta(days=4), generate_open=True)
    (order,) = run_time_rules(now).created
    finish(order, "bypass", mill)
    assert run_time_rules(now).created == []
