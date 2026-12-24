"""Trang luật: thêm, sửa, xoá, ô bị ẩn, luật trỏ sang Site khác."""

from __future__ import annotations

from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from apps.catalogs.models import EventType, Part
from apps.meters.models import Meter
from apps.planning.models import EventRule, MaintenancePlan, MeterRule, TimeRule
from apps.planning.rule_forms import RULE_FORMS
from tests.factories import make_meter

from .conftest import Mill, at, event_rule, every_rule, make_plan, time_rule, when_rule

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-041")]
WEEKLY = {
    "name": "Kiểm tra tuần",
    "active": "on",
    "anchor_at": "2026-12-01T08:00",
    "frequency": "1",
    "unit": "weeks",
    "periods_ahead": "1",
}


def new_url(plan: MaintenancePlan, kind: str) -> str:
    return f"/maintenance-plans/{plan.pk}/rules/{kind}/new/"


def rule_url(rule: Any, path: str = "") -> str:
    return f"/maintenance-plans/rules/{rule.kind}/{rule.pk}/{path}"


def fresh(plan: MaintenancePlan) -> MaintenancePlan:
    return MaintenancePlan.objects.get(pk=plan.pk)


def test_adding_a_rule_revokes_approval(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    client.force_login(mill.boss)
    page = client.get(new_url(plan, "time"))
    assert "trở về chưa duyệt" in page.content.decode()
    reply = client.post(new_url(plan, "time"), WEEKLY)
    assert reply["Location"] == f"/maintenance-plans/{plan.pk}/?tab=rules"
    rule = TimeRule.objects.get()
    assert (rule.anchor_at, rule.unit, rule.periods_ahead) == (at(1), "weeks", 1)
    assert not fresh(plan).approved
    row = client.get(reply["Location"]).context["rule_tables"][0]["rows"][0]
    assert (row.rule, row.following) == (rule, "Khi duyệt")
    assert client.get(new_url(plan, "sai")).status_code == 404


def test_edit_saves_and_only_schedule_revokes(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    rule = time_rule(plan, at(1), periods_ahead=1)
    client.force_login(mill.boss)
    original = client.get(rule_url(rule)).context["original"]
    data = WEEKLY | {"original": original}
    client.post(rule_url(rule), data | {"name": "Tên khác", "overview": "Riêng"})
    rule.refresh_from_db()
    assert (rule.name, rule.overview, fresh(plan).approved) == ("Tên khác", "Riêng", True)
    # Bản đang mở đã cũ: ô người kia sửa thì giữ, chỉ ghi ô vừa đổi ở đây.
    client.post(rule_url(rule), data | {"frequency": "2"})
    rule.refresh_from_db()
    assert (rule.name, rule.frequency, fresh(plan).approved) == ("Tên khác", 2, False)


def test_meter_rule_drops_fields_of_the_other_mode(client: Client, mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    client.force_login(mill.boss)
    assert b"rule-form.js" in client.get(new_url(plan, "meter")).content
    base = {"name": "Thay dầu", "active": "on", "meter": mill.meter.pk}
    both = {"compare": "gt", "threshold": "9", "frequency": "250", "start_at": "1000"}
    empty = client.post(new_url(plan, "meter"), base | {"mode": "every"})
    assert {"frequency", "start_at"} <= set(empty.context["form"].errors)
    zero = client.post(new_url(plan, "meter"), base | both | {"mode": "every", "frequency": "0"})
    assert "frequency" in zero.context["form"].errors
    client.post(new_url(plan, "meter"), base | both | {"mode": "every"})
    rule = MeterRule.objects.get()
    assert (rule.threshold, rule.frequency, rule.next_value) == (None, 250, 1000)
    shown = client.get(rule_url(rule)).context["form"]
    assert (str(shown["frequency"].value()), str(shown["start_at"].value())) == ("250", "1000")


def test_event_rule_form(client: Client, mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    client.force_login(mill.boss)
    kind = EventType.objects.create(name="Va đập")
    page = client.get(new_url(plan, "event"))
    assert page.context["form"].initial["asset"] == mill.machine
    data = {"name": "Sau va đập", "active": "on", "event_type": kind.pk, "asset": mill.machine.pk}
    client.post(new_url(plan, "event"), data)
    assert EventRule.objects.get().event_type == kind


@pytest.mark.fr("FR-001")
def test_rule_on_foreign_asset_is_hidden(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    hidden = [
        time_rule(plan, at(1), asset=mill.foreign),
        when_rule(plan, make_meter(mill.foreign, "Độ rung"), 5),
        event_rule(plan, mill.foreign, EventType.objects.create(name="Va đập")),
    ]
    client.force_login(mill.boss)
    page = client.get(f"/maintenance-plans/{plan.pk}/?tab=rules")
    MaintenancePlan.objects.update(approved=False)
    approve = f"/maintenance-plans/{plan.pk}/approve/"
    for text in (page.content.decode(), client.get(approve).content.decode()):
        assert mill.foreign.name not in text
        assert "Độ rung" not in text
        assert "lớn hơn 5" in text
    for rule in hidden:
        for path in ("", "delete/", "lines/parts/"):
            assert client.get(rule_url(rule, path)).status_code == 404, (rule, path)
            assert client.post(rule_url(rule, path), {}).status_code == 404
    foreign_meter = Meter.objects.get(asset=mill.foreign)
    for _, form in RULE_FORMS.values():
        fields = {n for n in form.base_fields if n in ("asset", "meter")}
        assert fields
        for name in fields:
            target = foreign_meter if name == "meter" else mill.foreign
            bad = form({name: str(target.pk)}, user=mill.boss, plan=plan)
            assert name in bad.errors


def test_rule_parts_and_delete(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    rule = every_rule(plan, mill.meter, 100, 100)
    part = Part.objects.create(name="Dầu", price=5)
    client.force_login(mill.boss)
    reply = client.post(
        rule_url(rule, "lines/parts/"), {"part": part.pk, "quantity": "4", "price": "5"}
    )
    assert reply.status_code == 200, reply.content.decode()
    line = rule.parts.get()
    assert (line.part, line.quantity) == (part, 4)
    assert (
        client.post(rule_url(rule, f"lines/parts/{line.pk}/"), {"action": "delete"}).status_code
        == 200
    )
    assert not rule.parts.exists()
    assert client.get(rule_url(rule, "delete/")).status_code == 200
    reply = client.post(rule_url(rule, "delete/"))
    assert reply["Location"].endswith("?tab=rules")
    assert not MeterRule.objects.exists()
    assert fresh(plan).approved


def test_new_rule_starts_now(client: Client, mill: Mill) -> None:
    client.force_login(mill.boss)
    form = client.get(new_url(make_plan(mill), "time")).context["form"]
    assert abs((form.initial["anchor_at"] - timezone.now()).total_seconds()) < 60
