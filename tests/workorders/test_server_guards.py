"""Khoá trường, quyền và tranh chấp được kiểm ở máy chủ, không dựa vào việc giao diện ẩn nút."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from decimal import Decimal
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from django.test import Client
from django.utils import timezone

from apps.accounts.models import Employee
from apps.catalogs import models as catalogs
from apps.core.models import Attachment
from apps.workorders.forms import WorkOrderForm
from apps.workorders.models import WorkOrder, WorkOrderCost, WorkOrderPart, WorkOrderTask
from apps.workorders.statuses import Status
from apps.workorders.transitions import apply
from tests.factories import UserFactory, grant_role, make_asset, make_work_order

from .conftest import Plant, noon
from .rules import LOCKS, STATUSES
from .test_order_form import PNG, save

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-033")]


def local(days: int) -> str:
    return f"{timezone.localtime(noon(days)):%Y-%m-%dT%H:%M}"


def stored(order: WorkOrder, name: str) -> Any:
    if name in ("related_assets", "email_recipients"):
        return sorted(getattr(order, name).values_list("pk", flat=True))
    if name == "image":
        return bool(order.image)
    return getattr(order, name)


def new_values(plant: Plant) -> dict[str, tuple[Any, Any]]:
    """Mỗi ô của form: (giá trị gửi lên, giá trị phải thấy trong DB nếu ô không khoá)."""
    root = plant.site_a.root
    other = make_asset("Máy thứ hai", root)
    near = make_asset("Bơm gần", root)
    member = UserFactory.create()
    plant.site_a.users.add(member)
    person = Employee.objects.create(name="Thợ hai")
    full = plant.orders[0]
    values: dict[str, tuple[Any, Any]] = {
        "asset": (other.pk, other),
        "related_assets": ([near.pk], [near.pk]),
        "image": (SimpleUploadedFile("a.png", PNG), True),
        "approver": (member.pk, member),
        "assignee": (person.pk, person),
        "email_recipients": ([person.pk], [person.pk]),
        "progress": ("55", Decimal(55)),
        "repair_time": ("3", Decimal(3)),
        "meter_when_done": ("12.5", Decimal("12.5")),
    }
    for name in (
        "project",
        "maintenance_type",
        "priority",
        "error_type",
        "error_level",
        "work_order_type",
        "downtime_type",
        "supplier",
    ):
        chosen = getattr(full, name)
        values[name] = (chosen.pk, chosen)
    for name in ("name", "overview", "description", "completion_notes", "problem", "cause"):
        values[name] = (f"mới {name}", f"mới {name}")
    values["solution"] = ("mới", "mới")
    for first, last in (
        ("planned_start", "planned_end"),
        ("actual_start", "actual_end"),
        ("downtime_from", "downtime_to"),
    ):
        values[first] = (local(-1), noon(-1))
        values[last] = (local(0), noon())
    for name in ("records_downtime", "records_breakdown_analysis"):
        values[name] = ("on", True)
    return values


@pytest.mark.parametrize("status", STATUSES)
def test_every_form_field_follows_its_lock_on_the_server(
    client: Client, plant: Plant, status: int
) -> None:
    values = new_values(plant)
    assert set(values) == set(WorkOrderForm.Meta.fields)
    order = make_work_order(plant.machine, "Tên cũ", status)
    before = {name: stored(order, name) for name in values}
    sent = {name: pair[0] for name, pair in values.items()}
    response = save(client, order, plant.manager, **sent)
    assert response.status_code == 302, response.context["problems"]
    order = WorkOrder.objects.get(pk=order.pk)
    wrong = [
        name
        for name, (_, wanted) in values.items()
        if stored(order, name) != (before[name] if status in LOCKS[name] else wanted)
    ]
    assert wrong == []


@pytest.mark.parametrize("status", STATUSES)
def test_existing_lines_follow_the_lock_on_edit_and_delete(
    client: Client, plant: Plant, status: int
) -> None:
    client.force_login(plant.manager)
    order = make_work_order(plant.machine, status=status)
    task = catalogs.Task.objects.create(name="Bôi trơn")
    part = catalogs.Part.objects.create(name="Dầu")
    cases: list[tuple[str, Any, dict[str, Any], str]] = [
        (
            "tasks",
            WorkOrderTask.objects.create(work_order=order, task=task),
            {"task": task.pk, "method": "sửa"},
            "method",
        ),
        (
            "parts",
            WorkOrderPart.objects.create(work_order=order, part=part),
            {"part": part.pk, "usage": "is_used", "description": "sửa"}
            | {"quantity": 1, "actual_quantity": 1, "price": 1},
            "description",
        ),
        (
            "costs",
            WorkOrderCost.objects.create(work_order=order, name="Thuê"),
            {"name": "Thuê", "description": "sửa", "estimated_quantity": 1}
            | {"estimated_price": 1, "actual_quantity": 1, "actual_price": 1},
            "description",
        ),
    ]
    for section, line, data, field in cases:
        address = f"/work-orders/{order.pk}/lines/{section}/{line.pk}/"
        locked = status in LOCKS[section]
        client.post(address, data | {"line_version": line.updated_at.isoformat()})
        line.refresh_from_db()
        assert getattr(line, field) == ("" if locked else "sửa"), section
        client.post(address, {"action": "delete"})
        assert getattr(order, section).exists() == locked, section


@pytest.mark.parametrize("status", STATUSES)
def test_task_groups_and_documents_follow_the_lock(
    client: Client, plant: Plant, status: int
) -> None:
    client.force_login(plant.manager)
    order = make_work_order(plant.machine, status=status)
    group = catalogs.TaskGroup.objects.create(name="Tháng")
    catalogs.Task.objects.create(name="Lau").groups.add(group)
    client.post(f"/work-orders/{order.pk}/task-groups/", {"groups": [group.pk]})
    locked = status in LOCKS["task_groups"]
    assert order.tasks.exists() != locked
    assert order.task_groups.exists() != locked
    upload = SimpleUploadedFile("a.pdf", b"%PDF-1.7")
    client.post(f"/chatter/workorder/{order.pk}/attach/", {"file": upload})
    assert Attachment.objects.exists() != (status in LOCKS["files"])


def test_side_actions_need_permission_and_site(client: Client, plant: Plant) -> None:
    guest = grant_role(UserFactory.create(), "guest")
    plant.site_a.users.add(guest)
    order = make_work_order(plant.machine)
    client.force_login(guest)
    assert client.get("/work-orders/new/").status_code == 403
    assert client.post(f"/work-orders/{order.pk}/task-groups/", {}).status_code == 403
    assert client.post(f"/work-orders/{order.pk}/", {"action": "notify"}).status_code == 403
    client.force_login(plant.manager)
    foreign = make_work_order(plant.foreign)
    assert client.post(f"/work-orders/{foreign.pk}/task-groups/", {}).status_code == 404
    assert client.post(f"/work-orders/{foreign.pk}/", {"action": "notify"}).status_code == 404


@pytest.mark.fr("FR-032")
@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_second_transition_waits_for_the_lock_then_is_refused() -> None:
    """Không khoá dòng thì phiên hai đọc trạng thái cũ và chuyển được lần nữa."""
    user = UserFactory.create(is_superuser=True)
    order = make_work_order(make_asset("Máy"), status=Status.CHECKED)

    def second() -> None:
        try:
            apply(order, "open", by=user)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=1) as pool:
        with transaction.atomic():
            apply(order, "open", by=user)
            waiting = pool.submit(second)
            with pytest.raises(FutureTimeout):
                waiting.result(timeout=1)
        with pytest.raises(ValidationError, match="không thực hiện được"):
            waiting.result(timeout=10)
