"""Nhật ký sinh phiếu, danh sách, cảnh báo ở trang chủ, báo phiếu sau khi nhập thông số."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.meters.models import MeterReading
from apps.planning.log_models import MAX_ATTEMPTS
from apps.planning.models import GenerationLog, MaintenancePlan, SchedulerHeartbeat
from tests.factories import UserFactory, grant_role

from .conftest import Mill, make_plan, orders_of, when_rule

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-045")]
PLANS = "/lists/maintenance-plans/"
LOGS = "/lists/generation-logs/"


def beat(minutes_ago: int) -> None:
    moment = timezone.now() - timedelta(minutes=minutes_ago)
    SchedulerHeartbeat.objects.update_or_create(
        pk=SchedulerHeartbeat.ONLY_ID, defaults={"beat_at": moment}
    )


def failed_log(mill: Mill, plan: MaintenancePlan, attempts: int = MAX_ATTEMPTS) -> GenerationLog:
    reading = MeterReading.objects.create(
        meter=mill.meter, read_at=timezone.now(), value=99, difference=0
    )
    rule = when_rule(plan, mill.meter, 50)
    return GenerationLog.objects.create(
        plan=plan,
        kind="meter",
        rule_id=rule.pk,
        rule_name=rule.name,
        reading=reading,
        result="failed",
        reason="Lỗi thử",
        attempts=attempts,
    )


def test_plan_list_shows_groups_and_presets(client: Client, mill: Mill) -> None:
    make_plan(mill, code="KH-1")
    make_plan(mill, name="Chưa duyệt", approved=False)
    make_plan(mill, name="Site khác", asset=mill.foreign)
    client.force_login(mill.reader)
    page = client.get(f"{PLANS}?view=list")
    assert {row.name for row in page.context["rows"]} == {"Bảo dưỡng máy nghiền", "Chưa duyệt"}
    assert "Site khác" not in page.content.decode()
    waiting = client.get(f"{PLANS}?view=list&preset=waiting").context["rows"]
    assert [row.name for row in waiting] == ["Chưa duyệt"]
    assert client.get(f"{PLANS}?view=list&approved=True").context["total"] == 1
    assert client.get(f"{PLANS}?view=list&q=nghiền").context["total"] == 2
    groups = [
        "code",
        "asset",
        "work_order_type",
        "project",
        "month",
        "approver",
        "assignee",
        "priority",
    ]
    for group in groups:
        nodes = client.get(f"{PLANS}?view=list&group={group}").context["nodes"]
        assert sum(node.group.count for node in nodes) == 2, group
    assert client.get(f"{PLANS}?view=chart").status_code == 200
    items = client.get("/lookup/maintenance-plans/?q=").json()["items"]
    assert len(items) == 2


@pytest.mark.fr("FR-001")
def test_logs_are_isolated_and_need_permission(client: Client, mill: Mill) -> None:
    own = failed_log(mill, make_plan(mill))
    foreign = GenerationLog.objects.create(
        plan=make_plan(mill, name="Kế hoạch kín", asset=mill.foreign),
        kind="time",
        rule_id=1,
        rule_name="Kín",
        result="failed",
    )
    client.force_login(mill.reader)
    assert client.get(LOGS).status_code in (403, 404)
    assert client.get(f"/maintenance-plans/logs/{own.pk}/").status_code == 403
    client.force_login(mill.boss)
    for query in ("", "&preset=failed", "&preset=exhausted", "&kind=meter", "&result=failed"):
        page = client.get(f"{LOGS}?view=list{query}")
        assert [row.pk for row in page.context["rows"]] == [own.pk], query
    for group in ("plan", "result", "kind", "day"):
        (node,) = client.get(f"{LOGS}?view=list&group={group}").context["nodes"]
        assert node.group.count == 1
    assert client.get(f"/maintenance-plans/logs/{own.pk}/").status_code == 200
    assert client.get(f"/maintenance-plans/logs/{foreign.pk}/").status_code == 404
    assert client.post(f"/maintenance-plans/logs/{foreign.pk}/").status_code == 404


def test_retry_button_creates_the_missing_order(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    log = failed_log(mill, plan)
    client.force_login(mill.boss)
    page = client.get(f"/maintenance-plans/logs/{log.pk}/")
    assert "ngừng tự thử lại" in page.content.decode()
    after = client.post(f"/maintenance-plans/logs/{log.pk}/", follow=True)
    (order,) = orders_of(plan)
    assert order.code in after.content.decode()
    assert "Thử lại ngay" not in after.content.decode()


def test_admin_reads_logs_without_seeing_plans(client: Client, mill: Mill) -> None:
    admin = grant_role(UserFactory.create(), "admin")
    mill.site.users.add(admin)
    log = failed_log(mill, make_plan(mill))
    client.force_login(admin)
    page = client.get(f"/maintenance-plans/logs/{log.pk}/")
    assert page.status_code == 200
    assert not page.context["can_retry"]
    assert client.post(f"/maintenance-plans/logs/{log.pk}/").status_code == 403


def test_home_warns_only_people_who_watch(client: Client, mill: Mill) -> None:
    beat(5)
    client.force_login(mill.boss)
    assert "Bộ định thời đã ngừng" not in client.get("/").content.decode()
    beat(30)
    failed_log(mill, make_plan(mill))
    failed_log(mill, make_plan(mill), attempts=1)
    text = client.get("/").content.decode()
    assert "Bộ định thời đã ngừng" in text
    assert "1 lần sinh phiếu bị lỗi" in text
    client.force_login(mill.reader)
    text = client.get("/").content.decode()
    assert "Bộ định thời" not in text
    assert "sinh phiếu bị lỗi" not in text


@pytest.mark.fr("FR-043")
def test_reading_page_reports_the_order(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    when_rule(plan, mill.meter, 50)
    client.force_login(mill.boss)
    form = {"read_at": "2026-12-02T08:00", "value": "10"}
    page = client.post(f"/meters/{mill.meter.pk}/", form, follow=True)
    assert "đã sinh phiếu" not in page.content.decode()
    page = client.post(f"/meters/{mill.meter.pk}/", form | {"value": "60"}, follow=True)
    (order,) = orders_of(plan)
    assert f"đã sinh phiếu {order.code}" in page.content.decode()
