"""Luật bị lỗi, hai người cùng làm một lúc, ràng buộc DB, tách quyền lập và duyệt."""

from __future__ import annotations

from collections.abc import Callable
from io import StringIO
from typing import Any

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.test import Client
from django.utils import timezone

from apps.assets.models import AssetEvent
from apps.catalogs.models import EventType
from apps.meters.services import delete_reading
from apps.planning import builder, triggers
from apps.planning.approval import approve_plan
from apps.planning.generation import run_time_rules
from apps.planning.models import GenerationLog, MaintenancePlan
from apps.planning.triggers import retry_failed
from apps.workorders.models import WorkOrder
from tests.assets.races import overlap
from tests.factories import UserFactory, grant_role

from .conftest import (
    Mill,
    at,
    build_mill,
    event_rule,
    grant,
    make_plan,
    orders_of,
    read,
    time_rule,
    when_rule,
)

pytestmark = pytest.mark.django_db
two_connections = pytest.mark.django_db(transaction=True, serialized_rollback=True)


@pytest.fixture
def broken(monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    """Dựng phiếu luôn lỗi; gọi hàm trả về để sửa."""

    def fail(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("hỏng")

    monkeypatch.setattr(triggers, "build_work_order", fail)
    return lambda: monkeypatch.setattr(triggers, "build_work_order", builder.build_work_order)


def race_mill() -> Mill:
    call_command("sync_roles", stdout=StringIO())
    return build_mill()


@pytest.mark.fr("FR-044")
def test_failed_event_rule_keeps_event_and_scheduler_retries(
    client: Client, mill: Mill, broken: Callable[[], None]
) -> None:
    kind = EventType.objects.create(name="Va đập")
    plan = make_plan(mill)
    event_rule(plan, mill.machine, kind)
    client.force_login(mill.boss)
    data = {"event_type": kind.pk, "occurred_at": "2026-12-01T08:00", "description": ""}
    client.post(f"/assets/{mill.machine.pk}/lines/events/", data)
    event = AssetEvent.objects.get()
    log = GenerationLog.objects.get()
    assert (log.result, log.event, log.attempts) == ("failed", event, 1)

    broken()
    call_command("run_scheduler", "--once", stdout=StringIO())
    log.refresh_from_db()
    (order,) = orders_of(plan)
    assert (log.result, log.work_order, order.source_event) == ("created", order, event)


@pytest.mark.fr("FR-043")
def test_failed_row_is_settled_when_reading_is_deleted(
    mill: Mill, broken: Callable[[], None]
) -> None:
    plan = make_plan(mill)
    when_rule(plan, mill.meter, 100)
    reading = read(mill.meter, 150, mill.boss)
    delete_reading(reading, by=mill.boss)
    broken()
    assert retry_failed() == 0
    log = GenerationLog.objects.get()
    assert (log.result, log.reason) == ("skipped", triggers.SOURCE_GONE)
    assert orders_of(plan) == []


def test_database_refuses_a_second_order_for_one_source(mill: Mill) -> None:
    plan = make_plan(mill)
    when_rule(plan, mill.meter, 100)
    kind = EventType.objects.create(name="Va đập")
    event_rule(plan, mill.machine, kind)
    read(mill.meter, 150, mill.boss)
    event = AssetEvent.objects.create(
        asset=mill.machine, event_type=kind, occurred_at=timezone.now()
    )
    triggers.evaluate_event_rules(event)
    orders = orders_of(plan)
    assert len(orders) == 2
    for order in orders:
        order.pk, order.code = None, f"{order.code}-2"
        with pytest.raises(IntegrityError, match="workorder_once_per"), transaction.atomic():
            order.save(force_insert=True)


@two_connections
def test_two_readings_at_once_open_one_order() -> None:
    mill = race_mill()
    plan = make_plan(mill)
    when_rule(plan, mill.meter, 100)
    errors = overlap(
        lambda: read(mill.meter, 150, mill.boss), lambda: read(mill.meter, 160, mill.boss)
    )
    assert errors == [None, None]
    assert mill.meter.readings.count() == 2
    assert len(orders_of(plan)) == 1
    results = GenerationLog.objects.values_list("result", flat=True)
    assert sorted(results) == ["created", "skipped"]
    connection.close()


@two_connections
def test_approval_meets_scheduler() -> None:
    mill = race_mill()
    plan = make_plan(mill, approved=False)
    time_rule(plan, at(1))
    errors = overlap(
        lambda: approve_plan(plan, by=mill.boss, now=at(1)), lambda: run_time_rules(at(1))
    )
    assert errors == [None, None]
    assert len(orders_of(plan)) == 1
    connection.close()


@pytest.mark.fr("FR-040")
def test_writer_cannot_approve_and_approver_cannot_write(client: Client, mill: Mill) -> None:
    def person(permission: str) -> Any:
        user = grant(grant_role(UserFactory.create(), "guest"), permission)
        mill.site.users.add(user)
        return user

    plan = make_plan(mill, approved=False)
    time_rule(plan, timezone.now())
    base = f"/maintenance-plans/{plan.pk}/"
    client.force_login(person("plan_create"))
    assert "Xem trước và duyệt" not in client.get(base).content.decode()
    assert client.get(f"{base}approve/").status_code == 403
    assert client.post(f"{base}approve/").status_code == 403
    assert client.get(f"{base}rules/time/new/").status_code == 200

    client.force_login(person("plan_approve"))
    assert client.get(base).context["form"] is None
    assert client.post(base, {"action": "save"}).status_code == 403
    assert client.get(f"{base}rules/time/new/").status_code == 403
    assert client.post(base, {"action": "approve"}).status_code == 302
    version = client.get(f"{base}approve/").context["version"]
    client.post(f"{base}approve/", {"version": version})
    assert MaintenancePlan.objects.get().approved
    assert WorkOrder.objects.count() == 1
