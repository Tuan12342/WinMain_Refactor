from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth.models import Permission
from django.utils import timezone

from apps.accounts.models import User
from apps.assets.models import Asset, Site
from apps.meters.models import Meter, MeterReading
from apps.meters.services import record_reading
from apps.planning.models import EventRule, MaintenancePlan, MeterRule, TimeRule
from apps.workorders.models import WorkOrder
from tests.factories import UserFactory, grant_role, grant_workflow, make_asset, make_meter
from tests.factories import make_site as site_for


def at(day: int, month: int = 12, year: int = 2026, hour: int = 8, minute: int = 0) -> datetime:
    return timezone.make_aware(datetime(year, month, day, hour, minute))


@dataclass
class Mill:
    """Hai Site. `boss` lập, duyệt kế hoạch và làm mọi việc với phiếu; `reader` chỉ xem."""

    boss: User
    reader: User
    site: Site
    machine: Asset
    foreign: Asset
    meter: Meter


def grant(user: User, *codenames: str) -> User:
    user.user_permissions.add(*Permission.objects.filter(codename__in=codenames))
    return User.objects.get(pk=user.pk)


def build_mill() -> Mill:
    boss = grant_workflow(grant_role(UserFactory.create(username="sep"), "maintenance_manager"))
    boss = grant(boss, "plan_create", "plan_approve", "meter_entry")
    reader = grant_role(UserFactory.create(username="xem"), "guest")
    root = make_asset("Xưởng Clinker")
    machine = make_asset("Máy nghiền", root, code="MN-01")
    foreign = make_asset("Lò hơi", make_asset("Xưởng khác"), code="LH-01")
    site = site_for("Site A", root, boss, reader)
    return Mill(boss, reader, site, machine, foreign, make_meter(machine))


@pytest.fixture
def mill(roles: None) -> Mill:
    return build_mill()


def make_plan(mill: Mill, *, approved: bool = True, **fields: Any) -> MaintenancePlan:
    fields = {"name": "Bảo dưỡng máy nghiền", "asset": mill.machine} | fields
    return MaintenancePlan.objects.create(approved=approved, created_by=mill.boss, **fields)


def time_rule(plan: MaintenancePlan, anchor: datetime, **fields: Any) -> TimeRule:
    fields = {"name": "Kiểm tra tuần", "frequency": 1, "unit": "weeks"} | fields
    return TimeRule.objects.create(plan=plan, anchor_at=anchor, **fields)


def when_rule(plan: MaintenancePlan, meter: Meter, threshold: Any, **fields: Any) -> MeterRule:
    fields = {"name": "Rung quá mức"} | fields
    return MeterRule.objects.create(
        plan=plan, meter=meter, mode="when", threshold=threshold, **fields
    )


def every_rule(
    plan: MaintenancePlan, meter: Meter, frequency: Any, start: Any, **fields: Any
) -> MeterRule:
    fields = {"name": "Thay dầu", "next_value": start} | fields
    return MeterRule.objects.create(
        plan=plan, meter=meter, mode="every", frequency=frequency, start_at=start, **fields
    )


def event_rule(plan: MaintenancePlan, asset: Asset, event_type: Any, **fields: Any) -> EventRule:
    fields = {"name": "Kiểm tra sau sự cố"} | fields
    return EventRule.objects.create(plan=plan, asset=asset, event_type=event_type, **fields)


def read(meter: Meter, value: Any, by: User) -> MeterReading:
    return record_reading(meter, value=Decimal(str(value)), read_at=at(1), notes="", by=by)


def orders_of(plan: MaintenancePlan) -> list[WorkOrder]:
    return list(plan.work_orders.select_related("status").order_by("pk"))


def starts(plan: MaintenancePlan) -> list[datetime | None]:
    return [order.planned_start for order in orders_of(plan)]
