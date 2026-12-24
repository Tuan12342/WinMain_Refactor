from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth.models import Permission
from django.utils import timezone

from apps.accounts.models import User
from apps.assets.models import Asset, Site
from apps.meters.models import Meter, MeterReading
from apps.meters.services import record_reading
from tests.factories import UserFactory, grant_role, make_asset, make_meter, make_site

START = timezone.make_aware(datetime(2026, 12, 1, 8))


@dataclass
class Hall:
    """Hai Site. `staff` là nhân viên tài sản; `keeper` là khách có thêm quyền `meter_entry`."""

    staff: User
    keeper: User
    guest: User
    site_a: Site
    machine: Asset
    foreign: Asset
    meter: Meter
    foreign_meter: Meter


def grant(user: User, *codenames: str) -> User:
    user.user_permissions.add(*Permission.objects.filter(codename__in=codenames))
    return User.objects.get(pk=user.pk)


@pytest.fixture
def hall(roles: None) -> Hall:
    staff = grant_role(UserFactory.create(username="taisan"), "asset_staff")
    keeper = grant(grant_role(UserFactory.create(username="thongso"), "guest"), "meter_entry")
    guest = grant_role(UserFactory.create(username="khach"), "guest")
    machine = make_asset("Máy nghiền", make_asset("Xưởng Clinker"), code="MN-01")
    foreign = make_asset("Lò hơi", make_asset("Xưởng khác"), code="LH-01")
    site_a = make_site("Site A", Asset.objects.get_parent(machine), staff, keeper, guest)
    make_site("Site B", Asset.objects.get_parent(foreign))
    return Hall(
        staff,
        keeper,
        guest,
        site_a,
        machine,
        foreign,
        make_meter(machine),
        make_meter(foreign, "Áp suất kín", "bar"),
    )


def read(
    meter: Meter, value: Any, by: User, *, day: int = 0, at: datetime | None = None, notes: str = ""
) -> MeterReading:
    moment = at or START + timedelta(days=day)
    return record_reading(meter, value=Decimal(str(value)), read_at=moment, notes=notes, by=by)


def last_of(meter: Meter) -> tuple[Any, ...]:
    meter.refresh_from_db()
    return (meter.last_value, meter.previous_value, meter.difference)


def differences(meter: Meter) -> list[int]:
    return [int(d) for d in meter.readings.order_by("pk").values_list("difference", flat=True)]
