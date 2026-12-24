"""Luật thông số và luật sự kiện, chạy ngay trong lúc nhập."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from apps.assets.models import AssetEvent
from apps.catalogs.models import EventType
from apps.core.models import GeneralSetting
from apps.meters.models import MeterReading
from apps.planning import builder, triggers
from apps.planning.generation import run_time_rules
from apps.planning.models import GenerationLog, MeterRule
from apps.planning.triggers import retry_failed
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import Status
from apps.workorders.transitions import apply
from tests.core.test_imports import confirm
from tests.factories import make_meter

from .conftest import Mill, at, event_rule, every_rule, make_plan, orders_of, read, time_rule
from .conftest import when_rule as when

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-043")]


def close(order: WorkOrder, mill: Mill, **fields: Any) -> None:
    WorkOrder.objects.filter(pk=order.pk).update(**fields)
    apply(order, "bypass", by=mill.boss)


@pytest.mark.parametrize(
    ("compare", "value", "fires"),
    [("gt", 101, True), ("gt", 100, False), ("lt", 99, True), ("lt", 100, False)],
)
def test_meter_when(mill: Mill, compare: str, value: int, fires: bool) -> None:
    plan = make_plan(mill)
    when(plan, mill.meter, 100, compare=compare)
    before = timezone.now()
    reading = read(mill.meter, value, mill.boss)
    orders = orders_of(plan)
    assert len(orders) == fires
    if fires:
        order = orders[0]
        assert order.source_reading == reading
        assert order.meter_at_generation == value
        assert order.asset == mill.machine
        assert order.planned_start is not None
        assert order.planned_start >= before
        assert order.scheduled_for is None
        assert GenerationLog.objects.get().result == "created"


def test_repeated_exceed_single_open_work_order(mill: Mill) -> None:
    plan = make_plan(mill)
    when(plan, mill.meter, 100, generate_open=True)
    for value in (110, 120, 130):
        read(mill.meter, value, mill.boss)
    first = orders_of(plan)[0]
    assert len(orders_of(plan)) == 1
    results = list(GenerationLog.objects.order_by("pk").values_list("result", flat=True))
    assert results == ["created", "skipped", "skipped"]
    close(first, mill)
    read(mill.meter, 140, mill.boss)
    assert len(orders_of(plan)) == 2


def test_meter_every_skips_multiple_steps(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, alarm_diff=10)
    read(mill.meter, 89, mill.boss)
    assert orders_of(plan) == []
    read(mill.meter, 350, mill.boss)
    assert [order.meter_frequency for order in orders_of(plan)] == [100]
    rule.refresh_from_db()
    assert rule.next_value == 400


def test_meter_every_early_warning_moves_to_next_step(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, alarm_diff=10, generate_open=True)
    read(mill.meter, 92, mill.boss)
    rule.refresh_from_db()
    assert rule.next_value == 200
    close(orders_of(plan)[0], mill)
    read(mill.meter, 150, mill.boss)
    assert len(orders_of(plan)) == 1


def test_meter_every_stops_at_end_value(mill: Mill) -> None:
    plan = make_plan(mill)
    every_rule(plan, mill.meter, 100, 100, end_value=150, generate_open=True)
    read(mill.meter, 100, mill.boss)
    close(orders_of(plan)[0], mill)
    read(mill.meter, 500, mill.boss)
    assert len(orders_of(plan)) == 1


def test_floating_meter_rule_counts_from_finished_value(mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100, is_floating=True, generate_open=True)
    read(mill.meter, 105, mill.boss)
    close(orders_of(plan)[0], mill, meter_when_done=Decimal(130))
    rule.refresh_from_db()
    assert rule.next_value == 230


def test_two_meters_same_unit_not_confused(mill: Mill) -> None:
    other = make_meter(mill.machine, "Giờ chạy bơm")
    plan = make_plan(mill)
    when(plan, mill.meter, 100)
    read(other, 500, mill.boss)
    assert orders_of(plan) == []


def test_failed_meter_rule_is_retried(mill: Mill, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = make_plan(mill)
    when(plan, mill.meter, 100)

    def fail(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("hỏng")

    monkeypatch.setattr(triggers, "build_work_order", fail)
    reading = read(mill.meter, 150, mill.boss)
    # Lỗi của luật không làm mất lần đọc.
    assert MeterReading.objects.filter(pk=reading.pk).exists()
    log = GenerationLog.objects.get()
    assert (log.result, log.attempts, log.reading) == ("failed", 1, reading)
    for _ in range(6):
        retry_failed()
    log.refresh_from_db()
    assert log.attempts == 5
    assert GenerationLog.objects.exhausted().count() == 1

    monkeypatch.setattr(triggers, "build_work_order", builder.build_work_order)
    assert retry_failed() == 0, "hết lượt thì chờ người bấm Thử lại"
    GenerationLog.objects.update(attempts=4)
    assert retry_failed() == 1
    log.refresh_from_db()
    assert (log.result, log.work_order) == ("created", orders_of(plan)[0])


def test_retry_settles_when_nothing_is_left_to_do(
    mill: Mill, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = make_plan(mill)
    rule = when(plan, mill.meter, 100)

    def fail(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("hỏng")

    monkeypatch.setattr(triggers, "build_work_order", fail)
    read(mill.meter, 150, mill.boss)
    MeterRule.objects.filter(pk=rule.pk).update(active=False)
    assert retry_failed() == 0
    log = GenerationLog.objects.get()
    assert log.result == "skipped"
    assert "tắt" in log.reason


def test_import_runs_rules_only_for_the_last_row(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    when(plan, mill.meter, 100)
    client.force_login(mill.boss)
    head = "Tài sản;Tên thông số;Ngày đọc;Giá trị;Ghi chú\n"
    row = "MN-01;Giờ chạy;02-12-2026 08:00;{};\n"
    assert confirm(client, "meter-readings", head + row.format(500) + row.format(50))["Location"]
    assert MeterReading.objects.count() == 2
    assert orders_of(plan) == []
    confirm(client, "meter-readings", head + row.format(50) + row.format(500))
    assert [order.meter_at_generation for order in orders_of(plan)] == [500]


@pytest.mark.fr("FR-044")
def test_event_rule_creates_work_order(client: Client, mill: Mill) -> None:
    hit, other = (EventType.objects.create(name=name) for name in ("Va đập", "Mất điện"))
    plan = make_plan(mill)
    event_rule(plan, mill.machine, hit)
    client.force_login(mill.boss)
    url = f"/assets/{mill.machine.pk}/lines/events/"
    data = {"occurred_at": "2026-12-01T08:00", "description": ""}
    client.post(url, data | {"event_type": other.pk})
    assert orders_of(plan) == []
    client.post(url, data | {"event_type": hit.pk})
    event = AssetEvent.objects.get(event_type=hit)
    assert [order.source_event for order in orders_of(plan)] == [event]
    # Sửa sự kiện cũ thì không sinh thêm.
    client.post(
        f"{url}{event.pk}/",
        data
        | {
            "event_type": hit.pk,
            "description": "x",
            "line_version": event.updated_at.isoformat(),
        },
    )
    event.refresh_from_db()
    assert event.description == "x"
    assert len(orders_of(plan)) == 1


@pytest.mark.fr("FR-040")
def test_generation_switch_blocks_all_rule_types(client: Client, mill: Mill) -> None:
    kind = EventType.objects.create(name="Va đập")
    plan = make_plan(mill)
    time_rule(plan, at(1))
    when(plan, mill.meter, 100)
    event_rule(plan, mill.machine, kind)
    client.force_login(mill.boss)

    def trigger_all() -> None:
        run_time_rules(at(1))
        read(mill.meter, 150, mill.boss)
        client.post(
            f"/assets/{mill.machine.pk}/lines/events/",
            {"event_type": kind.pk, "occurred_at": "2026-12-01T08:00", "description": ""},
        )

    GeneralSetting.objects.update_or_create(pk=1, defaults={"generation_enabled": False})
    trigger_all()
    assert orders_of(plan) == []
    GeneralSetting.objects.update(generation_enabled=True)
    trigger_all()
    assert len(orders_of(plan)) == 3


@pytest.mark.parametrize("state", [{"approved": False}, {"active": False}])
def test_meter_and_event_rules_need_approval_and_active(mill: Mill, state: dict[str, bool]) -> None:
    plan = make_plan(mill, approved=state.get("approved", True))
    when(plan, mill.meter, 100, active=state.get("active", True))
    read(mill.meter, 150, mill.boss)
    assert orders_of(plan) == []


def test_deleting_the_reading_keeps_the_order(mill: Mill) -> None:
    from apps.meters.services import delete_reading

    plan = make_plan(mill)
    when(plan, mill.meter, 100)
    reading = read(mill.meter, 150, mill.boss)
    delete_reading(reading, by=mill.boss)
    order = orders_of(plan)[0]
    assert order.source_reading is None
    assert order.meter_at_generation == 150
    assert order.status.code == Status.DRAFT
    assert timezone.now() - order.created_at < timedelta(minutes=1)
