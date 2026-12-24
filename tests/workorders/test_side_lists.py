from __future__ import annotations

from datetime import timedelta
from io import BytesIO

import pytest
from django.test import Client
from openpyxl import load_workbook

from apps.catalogs.models import Part, Task
from apps.core.lists.definition import find_list
from apps.workorders.models import DowntimeHistory, WorkOrderPart, WorkOrderTask
from tests.factories import UserFactory, grant_role, make_work_order

from .conftest import Plant, noon

pytestmark = pytest.mark.django_db
KEYS = ("work-order-tasks", "work-order-parts", "downtime")


@pytest.fixture
def lines(client: Client, plant: Plant) -> Plant:
    client.force_login(plant.manager)
    task, part = Task.objects.create(name="Bôi trơn"), Part.objects.create(name="Phớt")
    for order in (plant.orders[0], make_work_order(plant.foreign, "Phiếu lạ")):
        WorkOrderTask.objects.create(work_order=order, task=task, estimate_hours=2, actual_hours=5)
        WorkOrderPart.objects.create(
            work_order=order,
            part=part,
            quantity=1,
            actual_quantity=2,
            price=50,
            installed_at=noon(),
        )
        DowntimeHistory.objects.create(
            work_order=order,
            downtime_from=noon(-1),
            downtime_to=noon(-1) + timedelta(minutes=90),
            is_void=False,
        )
    DowntimeHistory.objects.create(
        work_order=plant.orders[1], downtime_from=noon(-9), downtime_to=noon(-8), is_void=True
    )
    return plant


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize("key", KEYS)
def test_every_view_group_and_export_respects_site(client: Client, lines: Plant, key: str) -> None:
    definition = find_list(key)
    assert definition is not None
    queries = [f"view={view}" for view in definition.views]
    queries += [f"group={group.key}" for group in definition.group_bys]
    queries += [f"preset={preset}" for preset in definition.presets]
    queries += [f"sort={c.key}" for c in definition.columns if c.sort]
    for query in queries:
        page = client.get(f"/lists/{key}/?{query}")
        assert page.status_code == 200, query
        text = page.content.decode()
        assert "Lò hơi" not in text, query
        assert "Phiếu lạ" not in text, query
    export = client.get(f"/lists/{key}/export/")
    sheet = load_workbook(BytesIO(b"".join(export.streaming_content))).active  # type: ignore[attr-defined]
    assert sheet is not None
    assert sheet.max_row == 1 + client.get(f"/lists/{key}/?view=list").context["total"]


@pytest.mark.parametrize("key", KEYS)
def test_side_lists_use_work_order_permission(client: Client, lines: Plant, key: str) -> None:
    client.force_login(grant_role(UserFactory.create(), "asset_staff"))
    assert client.get(f"/lists/{key}/").status_code == 403


@pytest.mark.fr("FR-036")
def test_void_downtime_hidden_until_asked(client: Client, lines: Plant) -> None:
    totals = {
        query: client.get(f"/lists/downtime/?view=list&{query}").context["total"]
        for query in ("", "void=all", "void=only", "void=sai")
    }
    assert totals == {"": 1, "void=all": 2, "void=only": 1, "void=sai": 1}
    (bar,) = client.get("/lists/downtime/?view=chart").context["bars"]
    assert (bar["count"], bar["value"]) == (1, 1.5)


def test_rows_link_to_their_order_and_show_difference(client: Client, lines: Plant) -> None:
    order = lines.orders[0]
    for key in KEYS:
        page = client.get(f"/lists/{key}/?view=list")
        assert f'href="/work-orders/{order.pk}/"' in page.content.decode()
    (row,) = client.get("/lists/work-order-tasks/?view=list").context["rows"]
    assert row.hours_difference == 3
    bars = client.get("/lists/work-order-parts/?view=chart").context["bars"]
    assert sum(bar["value"] for bar in bars) == 100 + 300000
