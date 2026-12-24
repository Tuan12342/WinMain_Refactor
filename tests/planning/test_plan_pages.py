"""Trang kế hoạch: tạo, sửa, duyệt, sinh ngay, xoá."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from apps.assets.models import Project
from apps.catalogs.models import Part
from apps.core.models import ChangeLog, GeneralSetting
from apps.meters.models import Meter
from apps.planning.forms import PlanCreateForm, PlanForm
from apps.planning.models import MaintenancePlan
from tests.factories import make_site
from tests.scoping import assert_form_rejects_foreign_ids, assert_url_isolated

from .conftest import Mill, make_plan, orders_of, time_rule, when_rule

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-040")]


def url(plan: MaintenancePlan, path: str = "") -> str:
    return f"/maintenance-plans/{plan.pk}/{path}"


def fresh(plan: MaintenancePlan) -> MaintenancePlan:
    return MaintenancePlan.objects.get(pk=plan.pk)


def shown(client: Client, plan: MaintenancePlan) -> dict[str, Any]:
    """Các ô người dùng đang thấy trên trang."""
    context = client.get(url(plan)).context
    form = context["form"]
    data = {"version": context["version"], "original": context["original"]}
    for name in form.fields:
        value = form[name].value()
        if isinstance(value, list | tuple):
            value = [getattr(item, "pk", item) for item in value]
        data[name] = "" if value is None else value
    return data


def said(client: Client, response: Any) -> str:
    page = client.get(response["Location"]) if response.status_code == 302 else response
    return " ".join(str(message) for message in page.context["messages"])


@pytest.mark.fr("FR-001")
def test_pages_are_isolated(client: Client, mill: Mill) -> None:
    own = make_plan(mill, approved=False)
    foreign = make_plan(mill, approved=False, asset=mill.foreign)
    for path in ("", "approve/", "delete/", "rules/time/new/", "lines/parts/"):
        assert_url_isolated(client, mill.boss, url(own, path), url(foreign, path))
    others = make_site("Site B", mill.foreign)
    bad = {
        type(mill.foreign): mill.foreign,
        Project: Project.objects.create(name="Dự án lạ", site=others),
    }
    assert_form_rejects_foreign_ids(lambda data: PlanCreateForm(data, user=mill.boss), bad)  # type: ignore[arg-type]
    assert_form_rejects_foreign_ids(
        lambda data: PlanForm(data, instance=own, user=mill.boss),
        bad,  # type: ignore[arg-type]
    )


def test_reader_sees_but_cannot_change(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    time_rule(plan, timezone.now())
    client.force_login(mill.reader)
    page = client.get(url(plan))
    assert page.context["form"] is None
    text = page.content.decode()
    assert "Lưu kế hoạch" not in text
    assert "Thêm luật" not in text
    for path, action in (
        ("", "save"),
        ("", "generate"),
        ("", "unapprove"),
        ("approve/", ""),
        ("delete/", ""),
        ("rules/time/new/", ""),
        ("lines/parts/", ""),
    ):
        assert client.post(url(plan, path), {"action": action}).status_code == 403, (path, action)
    assert client.get("/maintenance-plans/new/").status_code == 403
    assert orders_of(plan) == []
    assert fresh(plan).approved


def test_create_then_go_to_rules(client: Client, mill: Mill) -> None:
    client.force_login(mill.boss)
    data = {"name": "Đại tu máy nghiền", "asset": mill.machine.pk, "completion_days": 3}
    reply = client.post("/maintenance-plans/new/", data)
    plan = MaintenancePlan.objects.get()
    assert reply["Location"] == url(plan, "?tab=rules")
    assert (plan.name, plan.completion_days, plan.approved) == (data["name"], 3, False)
    assert plan.created_by == mill.boss
    assert "Chưa có luật nào" in client.get(reply["Location"]).content.decode()
    assert "name" in client.post("/maintenance-plans/new/", {}).context["form"].errors


def test_save_keeps_approval_but_new_asset_revokes_it(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    client.force_login(mill.boss)
    client.post(url(plan), shown(client, plan) | {"name": "Tên mới", "tab": "notes"})
    assert (fresh(plan).name, fresh(plan).approved) == ("Tên mới", True)
    reply = client.post(url(plan), shown(client, plan) | {"asset": mill.site.root_id})
    assert "phải duyệt lại" in said(client, reply)
    assert (fresh(plan).asset_id, fresh(plan).approved) == (mill.site.root_id, False)


def test_stale_page_keeps_both_edits_visible(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    client.force_login(mill.boss)
    old = shown(client, plan)
    client.post(url(plan), old | {"overview": "Của người kia"})
    page = client.post(url(plan), old | {"name": "Của tôi"})
    assert page.status_code == 200
    assert "vừa được người khác sửa" in " ".join(page.context["problems"])
    assert page.context["form"]["name"].value() == "Của tôi"
    assert (fresh(plan).name, fresh(plan).overview) == (plan.name, "Của người kia")


def test_error_opens_the_tab_that_has_it(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    client.force_login(mill.boss)
    page = client.post(url(plan), shown(client, plan) | {"completion_days": "-1", "tab": "parts"})
    assert page.context["active_tab"] == "general"
    assert "completion_days" in page.context["form"].errors


def test_approve_previews_then_generates(client: Client, mill: Mill) -> None:
    plan = make_plan(mill, approved=False)
    client.force_login(mill.boss)
    empty = client.get(url(plan, "approve/"))
    assert "chưa có luật nào đang bật" in empty.content.decode()
    assert (
        client.post(url(plan, "approve/"), {"version": empty.context["version"]}).status_code == 409
    )
    assert not fresh(plan).approved

    time_rule(plan, timezone.now() - timedelta(hours=1))
    reply = client.post(url(plan), shown(client, plan) | {"action": "approve", "name": "Lưu luôn"})
    assert reply["Location"] == url(plan, "approve/")
    page = client.get(reply["Location"])
    assert page.context["order_count"] == 1
    assert "Duyệt và sinh 1 phiếu" in page.content.decode()
    assert orders_of(plan) == []

    late = client.post(url(plan, "approve/"), {"version": "cũ"})
    assert late.status_code == 409
    assert not fresh(plan).approved
    done = client.post(url(plan, "approve/"), {"version": page.context["version"]})
    (order,) = orders_of(plan)
    assert order.code in said(client, done)
    assert fresh(plan).approved
    assert order.name
    history = client.get(url(plan, "?tab=history"))
    assert order.code in history.content.decode()
    assert client.get(url(plan, "approve/")).status_code == 302


@pytest.mark.fr("FR-046")
def test_generate_now_button(client: Client, mill: Mill) -> None:
    plan, other = make_plan(mill), make_plan(mill, name="Kế hoạch khác")
    anchor = timezone.now() + timedelta(days=3)
    for item in (plan, other):
        last = anchor - timedelta(days=7)
        time_rule(item, anchor, periods_ahead=1, last_scheduled_for=last, next_due=anchor)
    client.force_login(mill.boss)
    press = {"action": "generate"}

    reply = client.post(url(plan), shown(client, plan) | press)
    (order,) = orders_of(plan)
    assert f"Đã sinh 1 phiếu: {order.code}." in said(client, reply)
    assert orders_of(other) == []

    again = said(client, client.post(url(plan), shown(client, plan) | press))
    assert "Chưa có phiếu nào tới lượt" in again
    assert len(orders_of(plan)) == 1

    GeneralSetting.objects.update_or_create(pk=1, defaults={"generation_enabled": False})
    page = client.post(url(other), shown(client, other) | press, follow=True)
    assert orders_of(other) == []
    assert page.context["switched_off"]
    assert page.context["switched_off"] in " ".join(map(str, page.context["messages"]))

    waiting = make_plan(mill, name="Chưa duyệt", approved=False)
    time_rule(waiting, timezone.now())
    refused = client.post(url(waiting), shown(client, waiting) | press)
    assert "chưa được duyệt" in said(client, refused)
    assert orders_of(waiting) == []


def test_unapprove_and_delete(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    client.force_login(mill.boss)
    client.post(url(plan), shown(client, plan) | {"action": "unapprove"})
    assert not fresh(plan).approved
    reply = client.post(url(plan), {"action": "delete"})
    assert reply["Location"] == url(plan, "delete/")
    assert client.post(url(plan, "delete/"))["Location"] == "/lists/maintenance-plans/"
    assert not MaintenancePlan.objects.exists()


def test_plan_parts_are_edited_in_place(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    part = Part.objects.create(name="Vòng bi", price=1000)
    client.force_login(mill.boss)
    lines = url(plan, "lines/parts/")
    reply = client.post(lines, {"part": part.pk, "quantity": "2", "price": "5"})
    assert reply.status_code == 200, reply.content.decode()
    line = plan.parts.get()
    assert (line.part, line.quantity) == (part, 2)
    assert ChangeLog.objects.filter(field="parts").count() == 1
    assert client.post(f"{lines}{line.pk}/", {"action": "delete"}).status_code == 200
    assert not plan.parts.exists()
    assert fresh(plan).approved


def test_history_tab_of_asset_lists_plans(client: Client, mill: Mill) -> None:
    plan = make_plan(mill)
    client.force_login(mill.boss)
    page = client.get(f"/assets/{mill.machine.pk}/?tab=history")
    text = page.content.decode()
    if plan.name not in text:
        text = client.get(f"/assets/{mill.machine.pk}/tabs/history/").content.decode()
    assert plan.name in text


@pytest.mark.fr("FR-051")
def test_chart_gets_limits_of_live_rules(client: Client, mill: Mill) -> None:
    from .conftest import read

    plan, draft = make_plan(mill), make_plan(mill, approved=False)
    for owner, threshold in ((plan, 90), (plan, 80), (plan, 80), (draft, 70)):
        when_rule(owner, mill.meter, threshold)
    when_rule(plan, mill.meter, 60, active=False)
    read(mill.meter, 5, mill.boss)
    client.force_login(mill.boss)
    assert Meter.objects.count() == 1
    (series,) = client.get("/lists/meter-readings/timeline/").json()["series"]
    assert series["limits"] == [80, 90]
