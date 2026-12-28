"""Tab trên danh sách phiếu: số trên tab đúng bằng số dòng sẽ thấy."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import pytest
from django.http import QueryDict
from django.test import Client
from pytest_django import DjangoAssertNumQueries

from apps.accounts.models import User
from apps.core.lists.chips import chips_of
from apps.core.lists.tabs import TabLink, current_tab, tabs_of
from apps.core.models import ExportLog
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, make_work_order

from .conftest import LIST_URL, Plant, noon, state

pytestmark = pytest.mark.django_db


def tab(user: User, query: str, label: str) -> TabLink:
    return next(link for link in tabs_of(state(user, query)) if link.label == label)


def params(url: str) -> QueryDict:
    return QueryDict(urlsplit(url).query)


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize("extra", ["", "q=mở", "status", "group=status&preset=week"])
def test_tab_counts_match_rows(client: Client, plant: Plant, extra: str) -> None:
    make_work_order(plant.machine, "Mở chờ duyệt", Status.CHECKED, planned_start=noon())
    for name, due in (("Mở lạ", noon(-2)), ("Mở lạ nữa", noon(2))):
        make_work_order(plant.foreign, name, planned_start=noon(-3), planned_end=due)
    if extra == "status":
        extra = f"status={plant.orders[0].status_id}"
    client.force_login(plant.manager)
    links = client.get(f"{LIST_URL}?view=list&{extra}").context["quick_tabs"]
    assert [link.label for link in links] == [
        "Tất cả",
        "Của tôi",
        "Chưa hoàn thành",
        "Đã hoàn thành",
        "Quá hạn",
        "Chờ tôi duyệt",
        "Theo ngày",
        "Tồn từ web cũ",
    ]
    for link in links:
        page = client.get(link.url)
        assert page.context["total"] == link.count, link.label
        assert "Mở lạ" not in page.content.decode()
        (opened,) = [each.label for each in page.context["quick_tabs"] if each.is_current]
        assert opened == link.label
    if not extra:
        assert links[0].count == len(plant.orders) + 1
        assert {link.label for link in links if link.is_alert} == {"Quá hạn"}


def test_tab_replaces_tab_but_keeps_other_filters(plant: Plant) -> None:
    query = "view=kanban&preset=mine&preset=week&q=lò&group=status&sort=name&page=3"
    found = params(tab(plant.manager, query, "Quá hạn").url)
    assert found.getlist("preset") == ["week", "overdue"]
    assert (found["q"], found["group"], found["sort"], found["view"]) == (
        "lò",
        "status",
        "name",
        "kanban",
    )
    assert "page" not in found
    assert params(tab(plant.manager, query, "Tất cả").url).getlist("preset") == ["week"]


def test_two_tab_presets_light_no_tab(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    context = client.get(f"{LIST_URL}?view=list&preset=mine&preset=unfinished").context
    assert not any(link.is_current for link in context["quick_tabs"])
    assert [chip.label for chip in context["chips"]] == ["Của tôi", "Chưa hoàn thành"]
    assert context["total"] == 1


def test_current_tab_is_not_a_chip_and_survives_clearing(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    context = client.get(f"{LIST_URL}?view=kanban&preset=overdue&preset=week&q=lò").context
    assert [chip.label for chip in context["chips"]] == ["Tìm “lò”", "Công việc trong tuần"]
    assert dict(params(context["clear_url"]).lists()) == {"view": ["kanban"], "preset": ["overdue"]}
    offered = {label for label, _ in context["presets"]}
    assert "Công việc trong tháng" in offered
    assert not {"Của tôi", "Quá hạn", "Chờ tôi duyệt", "Công việc hàng ngày"} & offered


def test_empty_tab_names_the_tab(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    page = client.get(f"{LIST_URL}?view=list&preset=awaiting_me").content.decode()
    assert "Không có phiếu nào trong “Chờ tôi duyệt”" in page
    page = client.get(f"{LIST_URL}?view=list&preset=awaiting_me&q=xyz").content.decode()
    assert "Không có phiếu nào khớp" in page


def test_awaiting_tab_needs_approval_right(plant: Plant) -> None:
    worker = grant_role(UserFactory.create(), "maintenance_staff")
    plant.site_a.users.add(worker)
    shown = state(worker, "preset=awaiting_me")
    assert "Chờ tôi duyệt" not in {link.label for link in tabs_of(shown)}
    assert current_tab(shown) == ""
    assert [chip.label for chip in chips_of(shown, current_tab(shown) or "")] == ["Chờ tôi duyệt"]
    assert not shown.queryset().exists()


def test_counts_use_one_query(
    plant: Plant, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    shown = state(plant.manager, "preset=mine")
    str(shown.queryset().query)  # phạm vi Site đọc trước, trang danh sách luôn đọc nó
    with django_assert_num_queries(1):
        assert len(tabs_of(shown)) == 8


def test_export_log_keeps_tab_condition(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    reply: Any = client.get(f"{LIST_URL}export/?preset=overdue")
    b"".join(reply.streaming_content)
    log = ExportLog.objects.latest("pk")
    assert "Quá hạn" in str(vars(log))
