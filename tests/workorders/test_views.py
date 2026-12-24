from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from decimal import Decimal
from io import BytesIO
from typing import Any
from urllib.parse import urlencode

import pytest
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import Client
from openpyxl import load_workbook

from apps.assets.models import Project
from apps.workorders.forms import WorkOrderDraftForm
from apps.workorders.services import create_work_order
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, make_asset, make_work_order
from tests.scoping import make_two_sites

from .conftest import LIST_URL, Plant, definition, noon, results

pytestmark = pytest.mark.django_db


def events(client: Client, start: int, end: int, query: str = "") -> list[dict[str, Any]]:
    window = urlencode({"start": noon(start).isoformat(), "end": noon(end).isoformat()})
    found: list[dict[str, Any]] = client.get(f"{LIST_URL}events/?{query}&{window}").json()
    return found


@pytest.mark.fr("FR-039")
@pytest.mark.parametrize("query", ["", "preset=unfinished", "q=mở"])
def test_kanban_calendar_chart_same_rows(client: Client, plant: Plant, query: str) -> None:
    client.force_login(plant.manager)
    total = results(plant.manager, query).count()
    pages = {
        view: client.get(f"{LIST_URL}?view={view}&{query}").context
        for view in ("list", "kanban", "calendar", "chart")
    }
    assert {context["total"] for context in pages.values()} == {total}
    assert len(pages["list"]["rows"]) == total
    assert sum(len(column.rows) for column in pages["kanban"]["columns"]) == total
    assert sum(bar["count"] for bar in pages["chart"]["bars"]) == total
    dated = events(client, -500, 500, query)
    assert len(dated) + pages["calendar"]["undated"] == total


@pytest.mark.fr("FR-039")
def test_chart_bar_link_opens_the_same_rows(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    bars = client.get(f"{LIST_URL}?view=chart").context["bars"]
    for bar in bars:
        if bar["url"]:
            assert client.get(bar["url"]).context["total"] == bar["count"]
    assert [bar["label"] for bar in bars if not bar["url"]] == ["(Chưa có)"]


@pytest.mark.fr("FR-039")
def test_calendar_only_loads_visible_range(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    (late, today) = events(client, -5, 5)
    assert late["title"].endswith("(Quá hạn)")
    assert today["start"] == noon().replace(tzinfo=None).isoformat()
    # Phiếu kéo dài qua đầu khoảng vẫn phải hiện.
    assert [e["title"] for e in events(client, 1, 5)] == [today["title"]]
    assert client.get(f"{LIST_URL}events/?start=abc&end=").status_code == 400


@pytest.mark.fr("FR-039")
def test_kanban_loads_more_cards(client: Client, plant: Plant) -> None:
    for number in range(25):
        make_work_order(plant.machine, f"Loạt {number}")
    client.force_login(plant.manager)
    columns = client.get(f"{LIST_URL}?view=kanban&q=Loạt").context["columns"]
    (column,) = [column for column in columns if column.group.count]
    assert (column.group.count, len(column.rows)) == (25, 20)
    more = client.get(column.next_url)
    assert len(more.context["rows"]) == 5
    assert not more.context["next_url"]


@pytest.mark.fr("FR-070")
def test_export_matches_screen(client: Client, plant: Plant) -> None:
    make_work_order(plant.machine, "=1+1", planned_end=noon(-1))
    client.force_login(plant.manager)
    query = "view=list&preset=unfinished&sort=name"
    screen = client.get(f"{LIST_URL}?{query}")
    response = client.get(screen.context["export_url"])
    sheet = load_workbook(BytesIO(b"".join(response.streaming_content))).active  # type: ignore[attr-defined]
    assert sheet is not None
    header, *rows = sheet.iter_rows()
    columns = definition().columns
    assert [cell.value for cell in header] == [column.label for column in columns]
    items = list(screen.context["rows"])
    assert len(rows) == len(items) == 4
    for row, item in zip(rows, items, strict=True):
        for cell, column in zip(row, columns, strict=True):
            value = column.value(item)
            if isinstance(value, datetime):
                assert cell.value == value.astimezone(noon().tzinfo).replace(tzinfo=None)
            elif isinstance(value, Decimal):
                assert Decimal(str(cell.value)) == value
            else:
                assert (cell.value or "") == str(value or "")
    formula = next(row[1] for row in rows if row[1].value == "=1+1")
    assert formula.data_type == "s" or formula.data_type == "inlineStr"


@pytest.mark.fr("FR-001")
def test_every_list_url_respects_site(client: Client, plant: Plant) -> None:
    """Quản lý Site A không thấy tên phiếu hay tài sản của Site B ở bất kỳ cách xem nào."""
    client.force_login(plant.manager)
    for view in ("list", "kanban", "calendar", "chart"):
        page = client.get(f"{LIST_URL}?view={view}").content.decode()
        assert "Của Site khác" not in page
        assert "Lò hơi" not in page
    assert all("Của Site khác" not in event["title"] for event in events(client, -9, 9))
    for group in definition().group_bys:
        page = client.get(f"{LIST_URL}?group={group.key}").content.decode()
        assert "Lò hơi" not in page, group.key
        assert "Xưởng khác" not in page, group.key
    leaf = client.get(f"{LIST_URL}group/?group=asset&g={plant.foreign.pk}")
    assert not leaf.context["rows"].paginator.count


@pytest.mark.fr("FR-001")
def test_detail_isolated(client: Client, roles: None) -> None:
    sites = make_two_sites()
    own, foreign = sites.site_a.root, sites.site_b.root
    assert own is not None
    assert foreign is not None
    urls = [f"/work-orders/{make_work_order(asset).pk}/" for asset in (own, foreign)]
    client.force_login(sites.user_a)
    assert client.get(urls[0]).status_code == 200
    assert client.get(urls[1]).status_code == 404


@pytest.mark.parametrize("path", ["", "group/?g=1", "events/", "export/"])
def test_needs_view_permission(client: Client, plant: Plant, path: str) -> None:
    asset_staff = grant_role(UserFactory.create(), "asset_staff")
    plant.site_a.users.add(asset_staff)
    client.force_login(asset_staff)
    assert client.get(f"{LIST_URL}{path}").status_code == 403
    assert client.get("/lists/khong-co/").status_code == 404


def test_menu_marks_current_preset(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    for query, label in (("view=list", "Tất cả phiếu"), ("view=list&preset=overdue", "Quá hạn")):
        page = client.get(f"{LIST_URL}?{query}")
        current = [
            item["label"]
            for section in page.context["nav_sections"]
            for item in section["items"]
            if item["current"]
        ]
        assert current == [label]


@pytest.mark.fr("FR-030")
def test_codes_run_on(plant: Plant) -> None:
    codes = [make_work_order(plant.machine).code for _ in range(2)]
    first, second = (int(code[4:]) for code in codes)
    assert second == first + 1
    assert codes[0].startswith(f"WO{noon():%y}")
    assert len(codes[0]) == 9


def test_failed_creation_does_not_use_a_number(plant: Plant) -> None:
    before = make_work_order(plant.machine).code
    with pytest.raises(ValidationError):
        create_work_order(
            asset=plant.machine,
            name="Sai ngày",
            status=Status.OPEN,
            by=None,
            actual_start=noon(),
            actual_end=noon() - timedelta(days=1),
        )
    assert int(make_work_order(plant.machine).code[4:]) == int(before[4:]) + 1


@pytest.mark.fr("FR-001")
def test_project_must_belong_to_the_site_of_the_asset(plant: Plant) -> None:
    foreign = Project.objects.create(name="Dự án B", site=plant.site_b)
    with pytest.raises(ValidationError, match="không thuộc Site"):
        make_work_order(plant.machine, project=foreign)
    data = {"name": "A", "asset": plant.machine.pk, "project": foreign.pk}
    plant.site_b.users.add(plant.manager)
    form = WorkOrderDraftForm(data, user=plant.manager)
    assert "không thuộc Site" in str(form.errors)
    assert make_work_order(plant.foreign, project=foreign).project == foreign


@pytest.mark.fr("FR-030")
@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_creation_unique_codes() -> None:
    asset = make_asset("Máy")

    def create(_: int) -> str:
        try:
            return make_work_order(asset).code
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=6) as pool:
        codes = list(pool.map(create, range(24)))
    assert len(set(codes)) == 24
