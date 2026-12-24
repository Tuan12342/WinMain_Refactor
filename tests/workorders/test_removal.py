"""Xoá phiếu lập nhầm; phiếu do kế hoạch sinh hiện đường về kế hoạch."""

from __future__ import annotations

import pytest
from django.test import Client

from apps.repair_requests.states import State
from apps.workorders.models import WorkOrder
from tests.factories import UserFactory, grant_role, make_repair_request, make_work_order
from tests.scoping import assert_url_isolated

from .conftest import Plant

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-030")]


def url(order: WorkOrder, path: str = "delete/") -> str:
    return f"/work-orders/{order.pk}/{path}"


def test_delete_order(client: Client, plant: Plant) -> None:
    order = plant.orders[2]
    foreign = WorkOrder.objects.get(asset=plant.foreign)
    assert_url_isolated(client, plant.manager, url(order), url(foreign))
    assert client.post(url(order))["Location"] == "/lists/work-orders/"
    assert not WorkOrder.objects.filter(pk=order.pk).exists()
    assert WorkOrder.objects.filter(pk=foreign.pk).exists()


def test_finished_order_is_history(client: Client, plant: Plant) -> None:
    done = plant.orders[3]
    client.force_login(plant.manager)
    assert "Xoá phiếu" not in client.get(url(done, "")).content.decode()
    page = client.post(url(done))
    assert page.status_code == 409
    assert "lịch sử bảo trì" in page.context["error"]
    assert WorkOrder.objects.filter(pk=done.pk).exists()


def test_guest_cannot_delete(client: Client, plant: Plant) -> None:
    guest = grant_role(UserFactory.create(), "guest")
    plant.site_a.users.add(guest)
    client.force_login(guest)
    assert client.post(url(plant.orders[0])).status_code == 403
    assert "Xoá phiếu" not in client.get(url(plant.orders[0], "")).content.decode()


def test_order_links_back_to_plan(client: Client, plant: Plant) -> None:
    order = plant.orders[0]
    client.force_login(plant.manager)
    page = client.get(url(order, ""))
    assert f'href="/maintenance-plans/{order.plan_id}/"' in page.content.decode()
    assert page.context["source_plan"] == order.plan


@pytest.mark.fr("FR-024")
def test_deleting_the_order_reopens_its_request(client: Client, plant: Plant) -> None:
    request = make_repair_request(plant.machine, state=State.REQUESTED)
    order = make_work_order(plant.machine, "Sửa bơm", repair_request=request)
    client.force_login(plant.manager)
    client.post(url(order))
    request.refresh_from_db()
    assert request.state == State.NEW
