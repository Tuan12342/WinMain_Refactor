"""Tài sản ngừng sử dụng thì không luật nào sinh phiếu, và dùng lại thì không sinh bù."""

from __future__ import annotations

import pytest
from django.test import Client

from apps.assets.models import Asset, AssetEvent, AssetStatus
from apps.catalogs.models import EventType
from apps.planning.approval import forecast
from apps.planning.generation import run_time_rules
from apps.planning.models import GenerationLog
from apps.planning.scheduler import pending
from apps.planning.triggers import evaluate_event_rules

from .conftest import Mill, at, event_rule, make_plan, orders_of, read, starts, time_rule, when_rule

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-040")]


def set_status(asset: Asset, name: str) -> None:
    Asset.objects.filter(pk=asset.pk).update(status=AssetStatus.objects.get(name=name))


def test_only_the_retired_status_blocks_by_default() -> None:
    blocking = AssetStatus.objects.filter(blocks_generation=True)
    assert [status.name for status in blocking] == ["Ngừng sử dụng"]


def test_time_rule_skips_periods_and_resumes(mill: Mill) -> None:
    plan = make_plan(mill)
    time_rule(plan, at(1))
    run_time_rules(at(1))
    set_status(mill.machine, "Ngừng sử dụng")
    assert pending(at(8)) == []
    for moment in (at(8), at(9), at(15)):
        assert run_time_rules(moment).created == []
    logs = GenerationLog.objects.filter(result="skipped")
    assert [log.scheduled_for for log in logs.order_by("pk")] == [at(8), at(15)]
    assert all("Ngừng sử dụng" in log.reason for log in logs)
    set_status(mill.machine, "Đang sử dụng")
    assert run_time_rules(at(16)).created == []
    run_time_rules(at(22))
    assert starts(plan) == [at(1), at(22)]


@pytest.mark.parametrize("first", [True, False])
def test_future_periods_wait_for_the_asset(mill: Mill, first: bool) -> None:
    """Kỳ chưa tới hạn không mất nếu máy được dùng lại trước ngày đó."""
    plan = make_plan(mill)
    ahead = 0 if first else 1
    rule = time_rule(plan, at(20) if first else at(1), periods_ahead=ahead)
    if not first:
        run_time_rules(at(1))
    due = at(20) if first else at(8)
    set_status(mill.machine, "Ngừng sử dụng")
    assert run_time_rules(at(2)).created == []
    rule.refresh_from_db()
    assert forecast(rule, at(2)).next_due == due
    assert not GenerationLog.objects.filter(result="skipped").exists()
    set_status(mill.machine, "Đang sử dụng")
    (order,) = run_time_rules(at(3)).created
    assert order.scheduled_for == due


def test_meter_and_event_rules_are_blocked(mill: Mill) -> None:
    plan = make_plan(mill)
    kind = EventType.objects.create(name="Va đập")
    when_rule(plan, mill.meter, 100)
    event_rule(plan, mill.machine, kind)
    set_status(mill.machine, "Ngừng sử dụng")
    read(mill.meter, 150, mill.boss)
    event = AssetEvent.objects.create(asset=mill.machine, event_type=kind, occurred_at=at(1))
    assert evaluate_event_rules(event) == []
    assert orders_of(plan) == []
    assert list(GenerationLog.objects.values_list("result", flat=True)) == ["skipped"] * 2
    set_status(mill.machine, "Đang sử dụng")
    read(mill.meter, 150, mill.boss)
    assert len(orders_of(plan)) == 1


def test_pages_say_why_nothing_will_be_generated(client: Client, mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    time_rule(plan, at(1))
    set_status(mill.machine, "Ngừng sử dụng")
    client.force_login(mill.boss)
    approve = client.get(f"/maintenance-plans/{plan.pk}/approve/")
    assert approve.context["order_count"] == 0
    rules = client.get(f"/maintenance-plans/{plan.pk}/?tab=rules")
    for page in (approve, rules):
        assert "Tài sản đang ở trạng thái “Ngừng sử dụng”." in page.content.decode()
