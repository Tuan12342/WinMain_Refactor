"""Luật thời gian với đồng hồ giả lập: `now` luôn được đưa vào."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone

from apps.core.models import GeneralSetting
from apps.planning import builder, generation, journal
from apps.planning.approval import approve_plan
from apps.planning.generation import run_time_rules
from apps.planning.models import GenerationLog, TimeRule
from apps.workorders.models import WorkOrder
from apps.workorders.removal import delete_work_order
from apps.workorders.statuses import Status
from apps.workorders.transitions import apply
from tests.assets.races import overlap

from .conftest import Mill, at, build_mill, make_plan, orders_of, starts, time_rule

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-041")]


@pytest.mark.fr("FR-042")
def test_weekly_rule_matches_legacy(mill: Mill) -> None:
    """Luật 2993 của site cũ: mỗi tuần, sinh trước 1 kỳ, phiếu ra đời đúng 7 ngày trước hạn."""
    plan = make_plan(mill)
    rule = time_rule(plan, at(1), periods_ahead=1, last_scheduled_for=at(24, 11), next_due=at(1))
    created = []
    now = at(24, 11)
    while now <= at(22):
        for order in run_time_rules(now).created:
            created.append((timezone.localtime(now), order.planned_start))
        now += timedelta(hours=12)
    assert created == [
        (at(24, 11), at(1)),
        (at(1), at(8)),
        (at(8), at(15)),
        (at(15), at(22)),
        (at(22), at(29)),
    ]
    rule.refresh_from_db()
    assert rule.next_due == at(5, 1, 2027)
    assert rule.last_scheduled_for == at(29)


@pytest.mark.fr("FR-040")
def test_unapproved_plan_generates_nothing(mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    time_rule(plan, at(1))
    assert run_time_rules(at(2)).created == []
    assert not GenerationLog.objects.exists()


def test_inactive_rule_generates_nothing(mill: Mill) -> None:
    plan = make_plan(mill)
    time_rule(plan, at(1), active=False)
    assert run_time_rules(at(2)).created == []


def test_end_date_stops(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1), end_at=at(10))
    for day in range(1, 28):
        run_time_rules(at(day, hour=9))
    assert starts(plan) == [at(1), at(8)]
    rule.refresh_from_db()
    assert rule.next_due is None
    assert "hết hạn" in run_time_rules(at(28)).reasons[0]


def test_missed_periods_create_one(mill: Mill) -> None:
    plan = make_plan(mill)
    time_rule(plan, at(1), last_scheduled_for=at(1), next_due=at(8))
    run_time_rules(at(23))
    run_time_rules(at(23, minute=10))
    assert starts(plan) == [at(22)]
    assert "Bỏ qua 2 kỳ" in GenerationLog.objects.get().reason


@pytest.mark.fr("FR-040")
def test_first_approval_generates_immediately(mill: Mill) -> None:
    """Luật 3011: bắt đầu 27/10/2025 03:01, duyệt 03:03, hết hạn 31/10."""
    plan = make_plan(mill, approved=False)
    anchor = at(27, 10, 2025, hour=3, minute=1)
    rule = time_rule(plan, anchor, end_at=at(31, 10, 2025))
    result = approve_plan(plan, by=mill.boss, now=anchor + timedelta(minutes=2))
    assert [order.planned_start for order in result.created] == [anchor]
    for days in range(1, 30):
        run_time_rules(anchor + timedelta(days=days))
    assert len(orders_of(plan)) == 1
    rule.refresh_from_db()
    assert rule.next_due is None


@pytest.mark.fr("FR-042")
@pytest.mark.parametrize(("is_open", "status"), [(True, Status.OPEN), (False, Status.DRAFT)])
def test_generate_open_status(mill: Mill, is_open: bool, status: int) -> None:
    plan = make_plan(mill)
    time_rule(plan, at(1), generate_open=is_open)
    order = run_time_rules(at(1)).created[0]
    assert (order.status.code, order.generated_open) == (status, is_open)
    assert order.maintenance_type is not None
    assert order.maintenance_type.code == 1


def finish(order: WorkOrder, key: str, mill: Mill, **fields: Any) -> None:
    WorkOrder.objects.filter(pk=order.pk).update(**fields)
    apply(order, key, by=mill.boss)


def move_to(order: WorkOrder, code: int) -> None:
    from apps.catalogs.models import WorkOrderStatus

    WorkOrder.objects.filter(pk=order.pk).update(status=WorkOrderStatus.objects.get(code=code))


def test_floating_rule_continues_after_close_bypass_delete(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1), is_floating=True, generate_open=True)
    first = run_time_rules(at(1)).created[0]
    # Phiếu chưa đóng thì lịch đứng chờ, dù đã qua nhiều kỳ.
    waiting = run_time_rules(at(20))
    assert waiting.created == []
    assert first.code in waiting.reasons[0]

    move_to(first, Status.WAITING_CLOSE_CHECK)
    move_to(first, Status.WAITING_CLOSE)
    finish(first, "close", mill, actual_start=at(18), actual_end=at(19, hour=15))
    rule.refresh_from_db()
    assert rule.next_due == at(26, hour=15)
    assert run_time_rules(at(26)).created == []
    second = run_time_rules(at(26, hour=15)).created[0]

    before = timezone.now()
    finish(second, "bypass", mill)
    rule.refresh_from_db()
    assert rule.next_due is not None
    assert timedelta(0) <= rule.next_due - before - timedelta(weeks=1) < timedelta(minutes=2)

    third = run_time_rules(rule.next_due).created[0]
    before = timezone.now()
    delete_work_order(third, by=mill.boss)
    rule.refresh_from_db()
    assert rule.next_due is not None
    assert timedelta(0) <= rule.next_due - before - timedelta(weeks=1) < timedelta(minutes=3)


def test_closing_an_old_order_does_not_rewind_floating_rule(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1), is_floating=True, generate_open=True)
    old = run_time_rules(at(1)).created[0]
    finish(old, "bypass", mill)
    TimeRule.objects.filter(pk=rule.pk).update(next_due=at(8))
    run_time_rules(at(8))
    rule.refresh_from_db()
    due = rule.next_due
    move_to(old, Status.OPEN)
    finish(old, "bypass", mill)
    rule.refresh_from_db()
    assert rule.next_due == due


def test_one_broken_rule_does_not_stop_others(mill: Mill, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = make_plan(mill)
    time_rule(plan, at(1), name="Hỏng")
    time_rule(plan, at(1), name="Tốt")
    build = builder.build_work_order

    def fail_first(plan: Any, rule: Any, **options: Any) -> Any:
        order = build(plan, rule, **options)
        if rule.name == "Hỏng":
            raise RuntimeError("ổ đĩa đầy")
        return order

    monkeypatch.setattr(generation, "build_work_order", fail_first)
    result = run_time_rules(at(1))
    assert [order.name for order in result.created] == ["Tốt"]
    assert [order.name for order in orders_of(plan)] == ["Tốt"]
    failed = GenerationLog.objects.get(result="failed")
    assert (failed.rule_name, failed.attempts) == ("Hỏng", 1)
    assert "ổ đĩa" not in failed.reason
    run_time_rules(at(1, hour=9))
    failed.refresh_from_db()
    assert failed.attempts == 2

    monkeypatch.setattr(generation, "build_work_order", build)
    assert [order.name for order in run_time_rules(at(1, hour=10)).created] == ["Hỏng"]
    failed.refresh_from_db()
    assert failed.result == "created"


def test_crash_after_insert_is_atomic(mill: Mill, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tiến trình chết sau khi ghi phiếu, trước khi ghi mốc mới: không được để lại phiếu nào."""
    plan = make_plan(mill)
    rule = time_rule(plan, at(1))

    def die(*args: Any, **kwargs: Any) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(journal, "write", die)
        with pytest.raises(KeyboardInterrupt):
            run_time_rules(at(1))
    assert not orders_of(plan)
    rule.refresh_from_db()
    assert rule.last_scheduled_for is None
    assert len(run_time_rules(at(1)).created) == 1


def test_existing_order_of_a_period_is_not_repeated(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1))
    order = run_time_rules(at(1)).created[0]
    TimeRule.objects.filter(pk=rule.pk).update(last_scheduled_for=None, next_due=None)
    result = run_time_rules(at(1))
    assert result.created == []
    assert order.code in result.reasons[0]
    rule.refresh_from_db()
    assert rule.last_scheduled_for == at(1)


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_parallel_runs_no_duplicates() -> None:
    from io import StringIO

    from django.core.management import call_command

    call_command("sync_roles", stdout=StringIO())
    mill = build_mill()
    plan = make_plan(mill)
    for name in ("A", "B", "C"):
        time_rule(plan, at(1), name=name)
    errors = overlap(lambda: run_time_rules(at(1)), lambda: run_time_rules(at(1)))
    assert errors == [None, None]
    assert sorted(order.name for order in orders_of(plan)) == ["A", "B", "C"]
    assert set(GenerationLog.objects.values_list("result", flat=True)) == {"created"}
    connection.close()


def test_switch_is_read_each_run(mill: Mill) -> None:
    plan = make_plan(mill)
    time_rule(plan, at(1))
    GeneralSetting.objects.update_or_create(pk=1, defaults={"generation_enabled": False})
    assert "đang tắt" in run_time_rules(at(1)).reasons[0]
    GeneralSetting.objects.update(generation_enabled=True)
    assert len(run_time_rules(at(1)).created) == 1
