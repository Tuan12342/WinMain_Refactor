from __future__ import annotations

import re

import pytest
from django.test import Client

from apps.workorders.detail_context import TABS
from apps.workorders.forms import WorkOrderForm
from apps.workorders.progress import STEPS, steps_of
from apps.workorders.statuses import Status
from tests.factories import make_work_order

from .conftest import Plant
from .test_order_form import save

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-031")]


@pytest.mark.parametrize("status", [code for code in Status if code != Status.CANCELLED])
def test_every_status_has_one_step(status: Status) -> None:
    assert sum(status in codes for _, codes in STEPS) == 1
    assert [step.state for step in steps_of(status)].count("current") == 1


def test_steps_around_current() -> None:
    states = {step.label: step.state for step in steps_of(Status.WAITING_CLOSE)}
    assert states == {
        "Kiểm tra": "done",
        "Duyệt mở": "done",
        "Thực hiện": "done",
        "Duyệt đóng": "current",
        "Hoàn thành": "todo",
    }


def test_closed_order_shows_every_step_done(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, "Thay phớt", Status.DONE)
    client.force_login(plant.manager)
    page = client.get(f"/work-orders/{order.pk}/").content.decode()
    assert page.count("(đã xong)") == len(STEPS)
    assert page.count('aria-current="step"') == 1


def test_cancelled_has_no_bar(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, "Thay phớt", Status.CANCELLED)
    client.force_login(plant.manager)
    page = client.get(f"/work-orders/{order.pk}/").content.decode()
    assert steps_of(Status.CANCELLED) == []
    assert "order-steps" not in page
    assert f'<span class="badge status-8">{order.status}</span>' in page


def test_all_fields_are_still_on_the_page(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, "Thay phớt", Status.DRAFT, image="phieu/anh.png")
    client.force_login(plant.manager)
    response = client.get(f"/work-orders/{order.pk}/")
    page = response.content.decode()
    names = response.context["shown"].split(",")
    assert {"name", "asset", "related_assets", "progress", "image", "clear_image"} <= set(names)
    for name in names:
        found = re.findall(rf'<(?:input|select|textarea)[^>]* name="{name}"', page)
        assert len(found) == 1, name


def test_every_form_field_belongs_to_a_tab() -> None:
    placed = [name for _, fields in TABS.values() for name in fields]
    assert len(placed) == len(set(placed))
    # Ô xoá ảnh chỉ có khi phiếu đã có ảnh, nên không nằm trong base_fields.
    assert set(placed) - {"clear_image"} == set(WorkOrderForm.base_fields) - {"clear_image"}


def test_error_in_moved_field_opens_general_tab(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, "Thay phớt", Status.DRAFT)
    response = save(client, order, plant.manager, tab="parts", name="")
    assert response.status_code == 200
    assert response.context["active_tab"] == "general"


def test_summary_says_how_late(client: Client, plant: Plant) -> None:
    late = plant.orders[0]
    client.force_login(plant.manager)
    page = client.get(f"/work-orders/{late.pk}/").content.decode()
    assert "Quá hạn 1 ngày" in page
