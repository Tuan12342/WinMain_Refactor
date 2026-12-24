"""Nhật ký và file Excel không lộ Site khác; nhập và xoá cùng lúc; thông số mẫu."""

from __future__ import annotations

from collections.abc import Callable
from io import BytesIO
from itertools import pairwise

import pytest
from django.test import Client
from openpyxl import load_workbook

from apps.assets.relocation import relocate
from apps.meters.demo import LONG_HISTORY, SHORT_HISTORY, create_meters
from apps.meters.models import Meter, MeterReading
from apps.meters.services import delete_reading, update_meter
from tests.assets.races import overlap
from tests.factories import UserFactory, grant_role, make_asset, make_meter, make_site

from .conftest import START, Hall, differences, last_of, read
from .test_import_and_races import race_hall, two_connections

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-050")]


@pytest.mark.fr("FR-001")
def test_meter_log_hides_the_old_site_after_a_move(client: Client, hall: Hall) -> None:
    other = make_asset("Máy sấy", hall.site_a.root)
    update_meter(hall.meter, asset=other, by=hall.staff)
    elsewhere = make_asset("Xưởng C")
    viewer = grant_role(UserFactory.create(), "asset_staff")
    make_site("Site C", elsewhere, viewer)
    admin = grant_role(UserFactory.create(), "admin")
    relocate(
        other,
        target=elsewhere,
        location_code=None,
        moved_at=START,
        responsible=None,
        reason="",
        by=admin,
    )
    client.force_login(viewer)
    body = client.get(f"/chatter/meter/{hall.meter.pk}/").content.decode()
    assert "Xưởng Clinker" not in body
    assert "(thuộc Site khác)" in body


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize("key", ["meters", "meter-readings"])
def test_export_is_isolated(client: Client, hall: Hall, key: str) -> None:
    read(hall.meter, 1, hall.staff)
    MeterReading.objects.create(meter=hall.foreign_meter, read_at=START, value=1, difference=0)
    client.force_login(hall.staff)
    reply = client.get(f"/lists/{key}/export/")
    content = b"".join(reply.streaming_content)  # type: ignore[attr-defined]
    sheet = load_workbook(BytesIO(content)).active
    assert sheet is not None
    assert sheet.max_row == 2
    assert "Lò hơi" not in [cell.value for cell in sheet[2]]


@two_connections
@pytest.mark.parametrize("add_first", [True, False])
def test_reading_and_delete_at_once_keep_the_chain(add_first: bool) -> None:
    """Xoá dòng cuối đúng lúc có người nhập thêm."""
    staff, _, machine = race_hall()
    meter = make_meter(machine)
    read(meter, 10, staff)
    last = read(meter, 30, staff)
    steps: list[Callable[[], object]] = [
        lambda: read(meter, 70, staff),
        lambda: delete_reading(last, by=staff),
    ]
    assert overlap(*(steps if add_first else steps[::-1])) == [None, None]
    assert differences(meter) == [0, 60]
    assert last_of(meter) == (70, 10, 60)


def test_demo_meters_are_consistent(hall: Hall) -> None:
    """Dữ liệu của `seed_demo`: chênh lệch và giá trị cuối phải khớp với các lần đọc."""
    machine = hall.machine
    while machine.depth < 5:
        machine = make_asset(f"Cụm {machine.depth}", machine)
    created = create_meters(hall.staff)
    meters = list(Meter.objects.filter(asset=machine).order_by("pk"))
    assert len(meters) == 3
    assert created == LONG_HISTORY + 2 * SHORT_HISTORY
    for meter in meters:
        rows = list(meter.readings.order_by("pk"))
        assert rows[0].difference == 0
        assert all(b.difference == b.value - a.value for a, b in pairwise(rows))
        assert all(a.read_at < b.read_at for a, b in pairwise(rows))
        assert last_of(meter) == (rows[-1].value, rows[-2].value, rows[-1].difference)
