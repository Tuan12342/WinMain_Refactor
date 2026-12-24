from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import pytest
from django.db.models import QuerySet
from django.http import QueryDict
from django.utils import timezone

from apps.accounts.models import Department, Employee, User
from apps.assets.models import (
    Asset,
    AssetCategory,
    AssetClass,
    ImportanceLevel,
    LocationCode,
    Project,
    Site,
)
from apps.catalogs import models as catalogs
from apps.core.lists.definition import ListDefinition, find_list
from apps.core.lists.state import ListState
from apps.planning.models import EventRule, MaintenancePlan, MeterRule, TimeRule
from apps.workorders.models import WorkOrder, WorkOrderCost, WorkOrderPart
from apps.workorders.statuses import Status, start_of_today
from tests.factories import (
    UserFactory,
    grant_role,
    grant_workflow,
    make_asset,
    make_meter,
    make_site,
    make_work_order,
)

LIST_URL = "/lists/work-orders/"


def definition() -> ListDefinition:
    found = find_list("work-orders")
    assert found is not None
    return found


def state(user: User, query: str = "") -> ListState:
    return ListState(definition(), user, QueryDict(query))


def results(user: User, query: str = "") -> QuerySet[Any]:
    return state(user, query).queryset()


def names(user: User, query: str = "") -> set[str]:
    return set(results(user, query).values_list("name", flat=True))


def noon(days: int = 0) -> datetime:
    return start_of_today() + timedelta(days=days, hours=12)


@dataclass
class Plant:
    """Hai Site; Site A có đủ kiểu phiếu, gồm cả phiếu bỏ trống mọi trường tuỳ chọn."""

    manager: User
    employee: Employee
    site_a: Site
    site_b: Site
    machine: Asset
    foreign: Asset
    orders: list[WorkOrder] = field(default_factory=list)


@pytest.fixture
def plant(roles: None) -> Plant:
    manager = grant_workflow(
        grant_role(UserFactory.create(username="quanly"), "maintenance_manager")
    )
    employee = Employee.objects.create(name="Nguyễn Văn Thợ", user=manager)
    department = Department.objects.create(name="Xưởng cơ điện")
    partner = catalogs.Partner.objects.create(name="Công ty Bơm")
    place = AssetCategory.objects.get(depth=1, sys_code=AssetClass.LOCATION)
    root = make_asset("Xưởng Clinker", code="XC", category=place)
    machine = make_asset(
        "Máy nghiền",
        root,
        code="MN-01",
        importance=ImportanceLevel.objects.create(name="Rất quan trọng"),
        location_code=LocationCode.objects.create(name="Tầng 1", code="T1"),
        managing_department=department,
        partner=partner,
    )
    foreign = make_asset("Lò hơi", make_asset("Xưởng khác"), code="LH-01")
    site_a = make_site("Site A", root, manager)
    site_b = make_site("Site B", Asset.objects.get_parent(foreign))
    full: dict[str, Any] = {
        "maintenance_type": catalogs.MaintenanceType.objects.get(code=1),
        "priority": catalogs.Priority.objects.create(name="Cao", value=1),
        "error_type": catalogs.ErrorType.objects.create(name="Phần cơ khí"),
        "error_level": catalogs.ErrorLevel.objects.create(name="Nặng"),
        "work_order_type": catalogs.WorkOrderType.objects.create(name="Đại tu"),
        "downtime_type": catalogs.DowntimeType.objects.create(name="Sự cố"),
        "project": Project.objects.create(name="Dự án A", site=site_a),
        "supplier": partner,
        "approver": manager,
        "by": manager,
    }
    found = Plant(manager, employee, site_a, site_b, machine, foreign)
    specs: list[tuple[str, int, Asset, dict[str, Any]]] = [
        (
            "Mở, trễ",
            Status.OPEN,
            machine,
            full | {"assignee": employee, "planned_start": noon(-3), "planned_end": noon(-1)},
        ),
        (
            "Mở, hôm nay",
            Status.OPEN,
            machine,
            full | {"planned_start": noon(), "planned_end": noon(2)},
        ),
        ("Trống ngày", Status.DRAFT, root, {}),
        (
            "Đã đóng",
            Status.DONE,
            machine,
            full | {"planned_start": noon(-40), "planned_end": noon(-39), "progress": 100},
        ),
        (
            "Đã huỷ",
            Status.CANCELLED,
            root,
            {"assignee": employee, "planned_start": noon(-400), "planned_end": noon(-399)},
        ),
    ]
    for name, status, asset, fields in specs:
        found.orders.append(make_work_order(asset, name, status, **fields))
    make_work_order(foreign, "Của Site khác", planned_start=noon(), planned_end=noon())
    first = found.orders[0]
    # Mỗi loại luật sinh ra một phiếu, để nhóm và lọc theo luật có gì mà chia.
    plan = MaintenancePlan.objects.create(name="Kế hoạch", asset=machine)
    common: dict[str, Any] = {"plan": plan, "name": "Luật"}
    rules = {
        "time_rule": TimeRule.objects.create(**common, anchor_at=noon(), frequency=1),
        "meter_rule": MeterRule.objects.create(**common, meter=make_meter(machine), threshold=1),
        "event_rule": EventRule.objects.create(
            **common, asset=machine, event_type=catalogs.EventType.objects.create(name="Va đập")
        ),
    }
    for index, (name, rule) in zip((0, 1, 3), rules.items(), strict=True):
        order = found.orders[index]
        setattr(order, name, rule)
        order.plan = plan
        order.save(update_fields=[name, "plan"])
    part = catalogs.Part.objects.create(name="Vòng bi")
    WorkOrderPart.objects.create(
        work_order=first, part=part, quantity=2, actual_quantity=3, price=100000
    )
    WorkOrderCost.objects.create(
        work_order=first,
        name="Thuê ngoài",
        estimated_quantity=1,
        estimated_price=500000,
        actual_quantity=1,
        actual_price=450000,
    )
    return found


def month_key(moment: datetime) -> str:
    return timezone.localtime(moment).date().replace(day=1).isoformat()
