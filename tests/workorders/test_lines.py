from __future__ import annotations

from typing import Any

import pytest
from django.test import Client

from apps.catalogs.models import Part, Task, TaskGroup, Uom
from apps.core.models import ChangeLog
from apps.workorders.models import WorkOrder, WorkOrderPart, WorkOrderTask
from apps.workorders.services import update_tasks_from_groups
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, make_work_order

from .conftest import Plant
from .rules import LOCKS, STATUSES

pytestmark = pytest.mark.django_db
TOTALS = {"parts": "Tổng dự kiến: <strong>200,000</strong>. Tổng thực tế: <strong>300,000</strong>"}


@pytest.fixture
def order(client: Client, plant: Plant) -> WorkOrder:
    client.force_login(plant.manager)
    return make_work_order(plant.machine, status=Status.OPEN)


def url(order: WorkOrder, section: str, line: int | None = None) -> str:
    return f"/work-orders/{order.pk}/lines/{section}/" + (f"{line}/" if line else "")


@pytest.mark.fr("FR-035")
def test_costs_match_legacy_sample(client: Client, order: WorkOrder) -> None:
    part = Part.objects.create(name="Vòng bi")
    line = {"part": part.pk, "quantity": 2, "actual_quantity": 3, "price": 100000}
    page = client.post(url(order, "parts"), line | {"usage": "is_planning"}).content.decode()
    assert TOTALS["parts"] in page
    cost = {
        "name": "Thuê ngoài",
        "estimated_quantity": 1,
        "estimated_price": 500000,
        "actual_quantity": 1,
        "actual_price": 450000,
    }
    page = client.post(url(order, "costs"), cost).content.decode()
    assert "<strong>500,000</strong>. Tổng thực tế: <strong>450,000</strong>" in page
    # Tổng của phiếu đổi ngay trong cùng câu trả lời.
    assert 'id="order-costs" hx-swap-oob="true"' in page
    found: Any = WorkOrder.objects.with_costs().get(pk=order.pk)
    assert (found.estimated_cost, found.actual_cost) == (700000, 750000)
    assert "<dd>700,000</dd>" in page
    assert "<dd>750,000</dd>" in page


@pytest.mark.fr("FR-035")
def test_choosing_a_part_fills_but_does_not_save(client: Client, order: WorkOrder) -> None:
    uom = Uom.objects.create(name="Cái")
    part = Part.objects.create(name="Vòng bi", price=150000, uom=uom, description="SKF")
    page = client.post(url(order, "parts"), {"part": part.pk, "quantity": 4, "fill": "1"})
    form = page.context["panel"].form
    assert (form["price"].value(), form["uom"].value(), form["description"].value()) == (
        150000, uom.pk, "SKF",
    )  # fmt: skip
    assert form["quantity"].value() == "4"
    assert page.context["panel"].focus_id == "parts_quantity"
    assert not order.parts.exists()


def test_edit_delete_and_log(client: Client, order: WorkOrder) -> None:
    task = Task.objects.create(name="Bôi trơn", method="Bơm mỡ")
    client.post(url(order, "tasks"), {"task": task.pk, "estimate_hours": 2})
    line = order.tasks.get()
    stale = {"task": task.pk, "actual_hours": 9, "line_version": "cũ"}
    refilled = client.post(url(order, "tasks", line.pk), stale | {"fill": "1"})
    assert "người khác sửa" in refilled.content.decode()
    assert "người khác sửa" in client.post(url(order, "tasks", line.pk), stale).content.decode()
    fresh = {
        "task": task.pk, "estimate_hours": 2, "actual_hours": 3, "done": "on",
        "line_version": line.updated_at.isoformat(),
    }  # fmt: skip
    client.post(url(order, "tasks", line.pk), fresh)
    line.refresh_from_db()
    assert (line.actual_hours, line.done) == (3, True)
    client.post(url(order, "tasks", line.pk), {"action": "delete"})
    assert not order.tasks.exists()
    assert "vừa bị xoá" in client.post(url(order, "tasks", line.pk), fresh).content.decode()
    assert ChangeLog.objects.for_object(order).filter(field="tasks").count() == 3


@pytest.mark.fr("FR-031")
@pytest.mark.parametrize("section", ["tasks", "parts", "costs"])
@pytest.mark.parametrize("status", STATUSES)
def test_locked_lines_cannot_be_added(
    client: Client, plant: Plant, status: int, section: str
) -> None:
    client.force_login(plant.manager)
    order = make_work_order(plant.machine, status=status)
    data = {
        "tasks": {"task": Task.objects.create(name="Bôi trơn").pk},
        "parts": {"part": Part.objects.create(name="Dầu").pk, "usage": "is_planning"}
        | {"quantity": 1, "actual_quantity": 1, "price": 1},
        "costs": {"name": "Thuê"}
        | {"estimated_quantity": 1, "estimated_price": 1, "actual_quantity": 1, "actual_price": 1},
    }[section]
    page = client.post(url(order, section), data)
    locked = status in LOCKS[section]
    assert getattr(order, section).exists() != locked
    assert ("đã khoá" in page.content.decode()) == locked


def test_lines_need_change_permission_and_site(client: Client, plant: Plant) -> None:
    guest = grant_role(UserFactory.create(), "guest")
    plant.site_a.users.add(guest)
    order = make_work_order(plant.machine)
    client.force_login(guest)
    assert client.get(url(order, "costs")).status_code == 200
    assert client.post(url(order, "costs"), {"name": "A"}).status_code == 403
    client.force_login(plant.manager)
    foreign = make_work_order(plant.foreign)
    assert client.get(url(foreign, "costs")).status_code == 404
    assert client.post(url(foreign, "costs"), {"name": "A"}).status_code == 404
    assert client.get(url(order, "khong-co")).status_code == 404


def test_line_of_another_order_is_not_reachable(
    client: Client, plant: Plant, order: WorkOrder
) -> None:
    foreign = make_work_order(plant.foreign)
    line = WorkOrderPart.objects.create(work_order=foreign, part=Part.objects.create(name="Dầu"))
    page = client.post(url(order, "parts", line.pk), {"action": "delete"})
    assert "vừa bị xoá" in page.content.decode()
    assert WorkOrderPart.objects.filter(pk=line.pk).exists()


@pytest.mark.fr("FR-037")
def test_update_tasks_from_groups_attaches_and_is_repeatable(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    order = make_work_order(plant.machine, status=Status.DRAFT)
    group = TaskGroup.objects.create(name="Bảo dưỡng tháng")
    tasks = [
        Task.objects.create(name=name, method="Tay", estimate_hours=1) for name in ("Lau", "Siết")
    ]
    stopped = Task.objects.create(name="Bỏ", active=False)
    for task in (*tasks, stopped):
        task.groups.add(group)
    WorkOrderTask.objects.create(work_order=order, task=tasks[0], description="Đã có")
    other = make_work_order(plant.machine)
    address = f"/work-orders/{order.pk}/task-groups/"
    first = client.post(address, {"groups": [group.pk]}).content.decode()
    assert "Đã thêm 1 công việc" in first
    again = client.post(address, {"groups": [group.pk]}).content.decode()
    assert "Không có công việc nào mới" in again
    lines: list[Any] = list(order.tasks.order_by("pk").values_list("task__name", "method"))
    assert lines == [("Lau", ""), ("Siết", "Tay")]
    assert not other.tasks.exists()
    assert update_tasks_from_groups(order, by=plant.manager) == 0


@pytest.mark.fr("FR-038")
def test_parts_do_not_touch_the_catalog(client: Client, order: WorkOrder) -> None:
    part = Part.objects.create(name="Dầu", price=10)
    before = Part.objects.filter(pk=part.pk).values().get()
    line = {"part": part.pk, "quantity": 5, "actual_quantity": 5, "price": 99, "usage": "is_used"}
    client.post(url(order, "parts"), line)
    assert order.parts.count() == 1
    assert Part.objects.filter(pk=part.pk).values().get() == before
