from __future__ import annotations

from typing import Any

import pytest
from django.test import Client

from apps.catalogs.models import WorkOrderStatus
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, make_work_order

from .conftest import LIST_URL, Plant

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-039")]


def pk_of(code: int) -> int:
    return WorkOrderStatus.objects.get(code=code).pk


def move(client: Client, order: WorkOrder, source: int, **data: Any) -> Any:
    return client.post(f"/work-orders/{order.pk}/move/", {"source": pk_of(source), **data})


def test_drag_to_a_valid_column(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    order = make_work_order(plant.machine, status=Status.OPEN)
    reply = move(client, order, Status.OPEN, target=pk_of(Status.IN_PROGRESS)).json()
    assert reply["column"] == str(pk_of(Status.IN_PROGRESS))
    assert order.code in reply["card"]
    order.refresh_from_db()
    assert order.status.code == Status.IN_PROGRESS


def test_refusals_say_why(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    order = make_work_order(plant.machine, status=Status.IN_PROGRESS)
    invalid = move(client, order, Status.IN_PROGRESS, target=pk_of(Status.CHECKED))
    assert (invalid.status_code, "Không chuyển phiếu" in invalid.json()["error"]) == (409, True)
    undated = move(client, order, Status.IN_PROGRESS, target=pk_of(Status.WAITING_CLOSE))
    assert "ngày bắt đầu thực tế" in undated.json()["error"]
    stale = move(client, order, Status.OPEN, target=pk_of(Status.IN_PROGRESS))
    assert "Tải lại trang" in stale.json()["error"]
    guest = grant_role(UserFactory.create(), "guest")
    plant.site_a.users.add(guest)
    client.force_login(guest)
    denied = move(client, order, Status.IN_PROGRESS, target=pk_of(Status.CANCELLED))
    assert (denied.status_code, "không có quyền" in denied.json()["error"]) == (403, True)
    order.refresh_from_db()
    assert order.status.code == Status.IN_PROGRESS


def test_dangerous_move_asks_first(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    order = make_work_order(plant.machine, status=Status.OPEN)
    asked = move(client, order, Status.OPEN, action="bypass").json()
    assert set(asked) == {"confirm"}
    order.refresh_from_db()
    assert order.status.code == Status.OPEN
    assert "card" in move(client, order, Status.OPEN, action="bypass", confirmed="1").json()


@pytest.mark.fr("FR-001")
def test_move_respects_site(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    foreign = make_work_order(plant.foreign)
    assert move(client, foreign, Status.OPEN, action="start").status_code == 404


def test_board_shows_columns_the_viewer_can_reach(client: Client, plant: Plant) -> None:
    make_work_order(plant.machine, "Riêng", Status.CHECKED)

    def columns(query: str) -> dict[str, int]:
        page = client.get(f"{LIST_URL}?view=kanban&q={query}")
        return {c.group.value: c.group.count for c in page.context["columns"]}

    client.force_login(plant.manager)
    shown = columns("Riêng")
    assert shown[str(pk_of(Status.CHECKED))] == 1
    assert shown[str(pk_of(Status.OPEN))] == 0
    guest = grant_role(UserFactory.create(), "guest")
    plant.site_a.users.add(guest)
    client.force_login(guest)
    assert columns("Riêng") == {str(pk_of(Status.CHECKED)): 1}
