"""Trường hợp biên của M3, M5 và các điều kiện lọc chưa được kiểm ở chỗ khác."""

from __future__ import annotations

from typing import Any

import pytest
from django.test import Client

from apps.assets.models import Asset, AssetCategory, AssetClass
from apps.catalogs.models import MaintenanceType, WorkOrderStatus
from apps.workorders.models import WorkOrder, WorkOrderCost
from apps.workorders.statuses import Status
from tests.factories import make_asset
from tests.workorders.conftest import Plant, noon

from .helpers import period, sheet_rows, table_of

pytestmark = pytest.mark.fr("FR-060")


def status_ids(code: int) -> list[int]:
    return list(WorkOrderStatus.objects.filter(code=code).values_list("pk", flat=True))


def rows_of(client: Client, key: str, **data: Any) -> list[list[Any]]:
    return sheet_rows(client.get(f"/reports/{key}/export/", period(**data)))


def codes_of(client: Client, key: str, **data: Any) -> set[str]:
    return {line[0] for line in table_of(rows_of(client, key, **data), "Mã CV")[1]}


def add_cost(order: WorkOrder, amount: int) -> None:
    WorkOrderCost.objects.create(
        work_order=order,
        name="Thuê ngoài",
        estimated_quantity=1,
        estimated_price=amount,
        actual_quantity=1,
        actual_price=amount + 1000,
    )


@pytest.fixture
def viewer(client: Client, plant: Plant) -> Plant:
    done = plant.orders[3]
    done.actual_start, done.actual_end = noon(-40), noon(-38)
    done.save()
    add_cost(plant.orders[1], 200000)
    add_cost(done, 300000)
    client.force_login(plant.manager)
    return plant


@pytest.mark.parametrize(
    ("key", "code", "estimated", "actual"),
    [("m3", Status.OPEN, 900000, 951000), ("m5", Status.DONE, 300000, 301000)],
)
def test_totals_equal_sum_of_rows_for_m3_and_m5(
    client: Client, viewer: Plant, key: str, code: int, estimated: int, actual: int
) -> None:
    rows = rows_of(client, key, status=status_ids(code))
    head, lines = table_of(rows, "Mã CV")
    total = next(row for row in rows if row[0] == "Tổng:")
    for label, expected in (("Chi Phí Ước Tính", estimated), ("Chi Phí Thực Tế", actual)):
        index = head.index(label)
        assert total[index] == sum(line[index] for line in lines) == expected


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize(("key", "code"), [("m3", Status.OPEN), ("m5", Status.DONE)])
def test_m3_and_m5_respect_site(client: Client, viewer: Plant, key: str, code: int) -> None:
    foreign = WorkOrder.objects.get(name="Của Site khác")
    WorkOrder.objects.filter(pk=foreign.pk).update(
        status=WorkOrderStatus.objects.get(code=code), actual_end=noon()
    )
    found = codes_of(client, key, status=status_ids(code))
    assert found
    assert foreign.code not in found


def test_assignee_and_maintenance_type_filters(client: Client, viewer: Plant) -> None:
    orders = viewer.orders
    assert codes_of(client, "m4", assignee=viewer.employee.pk) == {orders[0].code, orders[4].code}
    periodic = MaintenanceType.objects.get(code=1).pk
    assert codes_of(client, "m4", maintenance_type=[periodic]) == {
        orders[index].code for index in (0, 1, 3)
    }


def test_lifetime_category_filter_and_reversed_range(client: Client, viewer: Plant) -> None:
    root = Asset.objects.get(code="XC")
    tools = AssetCategory.objects.get(depth=1, sys_code=AssetClass.TOOL)
    make_asset("Cờ lê lực", root, category=tools)

    def names(**data: Any) -> set[str]:
        response = client.get("/reports/lifetime/export/", {"root": root.pk, **data})
        return {line[1] for line in table_of(sheet_rows(response), "STT")[1]}

    assert names() == {"Máy nghiền", "Cờ lê lực"}
    assert names(category=tools.pk) == {"Cờ lê lực"}
    page = client.get("/reports/lifetime/", {"root": root.pk, "years_from": 5, "years_to": 1})
    assert "years_to" in page.context["form"].errors
