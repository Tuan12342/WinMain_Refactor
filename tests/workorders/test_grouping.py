from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from apps.core.lists import base_view
from apps.core.lists.definition import GroupBy
from apps.core.lists.grouping import EMPTY_LABEL, groups_of, narrow
from tests.factories import make_asset, make_work_order

from .conftest import LIST_URL, Plant, definition, month_key, results

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-070")]
GROUP_KEYS = [group.key for group in definition().group_bys]


def group_by(key: str) -> GroupBy:
    found = definition().group_by(key)
    assert found is not None
    return found


LEGACY_GROUPS = {  # `group_by` trong screen-catalog.md, mục 383 → kiểu nhóm ở đây
    "assign_to": "assignee",
    "assign_to_approve": "approver",
    "priority": "priority",
    "work_order_status": "status",
    "maintenance_type": "maintenance_type",
    "project_id": "project",
    "error_type_id": "error_type",
    "error_level": "error_level",
    "sugested_start_date": "start_month",
    "asset_base_name": "asset_name",
    "main_asset_id": "asset",
    "parent_id": "asset_parent",
    "asset_location_code": "asset_location",
    "asset_department_using": "asset_department",
    "categ_id": "asset_category",
    "downtime_type_id": "downtime_type",
    "work_order_type_id": "work_order_type",
    "supplier": "supplier",
    "asset_customer": "asset_partner",
}
RULE_GROUPS = ["event_rule", "meter_rule", "time_rule"]  # đi kèm ba bộ lọc sẵn theo luật


def test_list_has_every_legacy_group() -> None:
    assert len(LEGACY_GROUPS) == 19
    assert sorted(GROUP_KEYS) == sorted([*LEGACY_GROUPS.values(), *RULE_GROUPS])


@pytest.mark.parametrize("key", GROUP_KEYS)
def test_each_group_by(plant: Plant, key: str) -> None:
    items, by = results(plant.manager), group_by(key)
    groups = groups_of(definition(), items, by)
    assert sum(group.count for group in groups) == items.count() == 5
    assert len({group.value for group in groups}) == len(groups) >= 2
    seen: list[int] = []
    for group in groups:
        rows = list(narrow(items, by, group.value).values_list("pk", flat=True))
        assert len(rows) == group.count, group
        seen += rows
    assert sorted(seen) == sorted(items.values_list("pk", flat=True))


def test_group_totals_add_parts_and_costs(plant: Plant) -> None:
    groups = groups_of(definition(), results(plant.manager), group_by("assignee"))
    by_label = {group.label: group.totals for group in groups}
    assert by_label[str(plant.employee)] == [Decimal(700000), Decimal(750000)]
    assert by_label[EMPTY_LABEL] == [Decimal(0), Decimal(0)]


def test_groups_follow_catalog_order_with_empty_last(plant: Plant) -> None:
    labels = [g.label for g in groups_of(definition(), results(plant.manager), group_by("status"))]
    assert labels == [
        "Mở",
        "Yêu cầu định kỳ,chờ kiểm tra",
        "Đóng, Hoàn thành",
        "Đóng, Không hoàn thành",
    ]
    months = groups_of(definition(), results(plant.manager), group_by("start_month"))
    assert months[-1].label == EMPTY_LABEL
    assert [g.value for g in months[:-1]] == sorted(g.value for g in months[:-1])


@pytest.mark.parametrize(
    ("kind", "value", "label"),
    [
        ("month", "2027-01-01", "Tháng 01/2027"),
        ("week", "2026-12-28", "Tuần 53/2026"),
        ("year", "2027-01-01", "Năm 2027"),
    ],
)
def test_periods_use_vietnam_time_and_iso_weeks(
    plant: Plant, kind: str, value: str, label: str
) -> None:
    # 00:30 ngày 01/01/2027 ở Việt Nam vẫn là năm 2026 theo UTC.
    moment = timezone.make_aware(datetime(2027, 1, 1, 0, 30))
    make_work_order(plant.machine, "Đêm giao thừa", planned_start=moment)
    items = results(plant.manager, "q=giao thừa")
    by = GroupBy("x", "x", "planned_start", kind=kind)  # type: ignore[arg-type]
    (group,) = groups_of(definition(), items, by)
    assert (group.value, group.label) == (value, label)
    assert narrow(items, by, group.value).count() == 1


def test_three_level_grouping_with_nulls(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    query = "view=list&group=status,assignee,start_month"
    page = client.get(f"{LIST_URL}?{query}")
    assert page.context["nodes"][0].group.label == "Mở"

    first = plant.orders[0]
    status = str(first.status_id)
    second = client.get(f"{LIST_URL}group/?{query}&g={status}").context["nodes"]
    assert [node.group.label for node in second] == [str(plant.employee), EMPTY_LABEL]
    third = client.get(second[1].url).context["nodes"]
    today = plant.orders[1].planned_start
    assert today is not None
    assert [(n.group.value, n.group.count) for n in third] == [(month_key(today), 1)]
    leaf = client.get(third[0].url)
    assert [row.name for row in leaf.context["rows"]] == ["Mở, hôm nay"]

    # Mọi cấp đều trống: phiếu nháp chưa giao, chưa có ngày.
    draft = plant.orders[2]
    leaf = client.get(f"{LIST_URL}group/?{query}&g={draft.status_id}&g=&g=")
    assert [row.name for row in leaf.context["rows"]] == ["Trống ngày"]


@pytest.mark.parametrize(
    "path", ["", "&g=abc", "&g=1&g=x&g=y&g=z", "&g=99999999999999999999", "&g=%00"]
)
def test_bad_group_path_is_not_found_or_empty(client: Client, plant: Plant, path: str) -> None:
    client.force_login(plant.manager)
    response = client.get(f"{LIST_URL}group/?group=status{path}")
    assert response.status_code == 404 or not response.context["rows"].paginator.count


@pytest.mark.parametrize("value", ["2026-13-01", "abc", "2026-12-02", "9999-12-01"])
def test_bad_period_is_not_found(client: Client, plant: Plant, value: str) -> None:
    client.force_login(plant.manager)
    url = f"{LIST_URL}group/?group=start_month&g={value}"
    assert client.get(url).status_code == 404


def test_group_leaf_has_pages(client: Client, plant: Plant) -> None:
    for number in range(55):
        make_work_order(plant.machine, f"Loạt {number}")
    client.force_login(plant.manager)
    url = f"{LIST_URL}group/?view=list&q=Loạt&group=status&g={plant.orders[0].status_id}"
    page = client.get(url)
    assert len(page.context["rows"]) == 50
    assert len(client.get(page.context["next_url"]).context["rows"]) == 5


@pytest.mark.parametrize("path", ["", "&g={status}"])
def test_many_groups_come_in_parts(
    client: Client, plant: Plant, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    monkeypatch.setattr(base_view, "GROUPS_PER_PAGE", 3)
    status = str(plant.orders[0].status_id)
    for number in range(5):
        make_work_order(make_asset(f"Bơm {number}", plant.site_a.root))
    client.force_login(plant.manager)
    query = "group=status,asset&view=list" if path else "group=asset&view=list"
    first = f"{LIST_URL}{'group/' if path else ''}?{query}{path.format(status=status)}"
    page = client.get(first)
    seen = [node.group.value for node in page.context["nodes"]]
    assert len(seen) == 3
    while page.context["more_url"]:
        hidden = page.context["hidden_count"]
        page = client.get(page.context["more_url"])
        seen += [node.group.value for node in page.context["nodes"]]
        assert page.context["hidden_count"] == max(0, hidden - 3)
    items = results(plant.manager, f"status={status}" if path else "")
    every = groups_of(definition(), items, group_by("asset"))
    assert sorted(seen) == sorted(group.value for group in every)
    assert client.get(f"{LIST_URL}group/?{query}&from=abc").status_code == 200
