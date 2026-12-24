"""Tìm lại lần đọc cũ để sửa; hai người cùng sửa; thông số cũ trùng tên."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.meters.models import Meter, MeterReading
from tests.core.test_imports import confirm, upload
from tests.factories import make_meter

from .conftest import START, Hall, read

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-050")]
AT = "2026-12-01T08:00"


def test_old_reading_can_be_found_and_fixed(client: Client, hall: Hall) -> None:
    rows = [read(hall.meter, n, hall.staff, day=n, notes=f"Lần {n}") for n in range(45)]
    client.force_login(hall.keeper)
    listed = client.get("/lists/meter-readings/?view=list&sort=read_at").content.decode()
    assert "Lần 0" in listed
    show = f"/meters/readings/{rows[0].pk}/show/"
    assert show in listed
    target = client.get(show)["Location"]
    assert target == f"/meters/{hall.meter.pk}/?page=3#reading-{rows[0].pk}"
    body = client.get(target).content.decode()
    assert f'id="reading-{rows[0].pk}"' in body
    assert f'href="/meters/readings/{rows[0].pk}/"' in body
    assert "41–45 trong 45" in body


def original(client: Client, url: str) -> str:
    return str(client.get(url).context["original"])


def test_two_people_correct_one_reading(client: Client, hall: Hall) -> None:
    reading = read(hall.meter, 5, hall.staff)
    client.force_login(hall.keeper)
    url = f"/meters/readings/{reading.pk}/"
    opened = original(client, url)
    client.post(url, {"read_at": AT, "value": "9", "notes": "", "original": opened})

    # Người thứ hai mở trang từ trước, chỉ thêm ghi chú: giá trị vừa sửa phải còn.
    client.post(url, {"read_at": AT, "value": "5.000", "notes": "Ca tối", "original": opened})
    reading.refresh_from_db()
    assert (reading.value, reading.notes) == (9, "Ca tối")

    clash = {"read_at": AT, "value": "7", "notes": "", "original": opened}
    page = client.post(url, clash)
    assert "Người khác cũng vừa sửa: Giá trị (đang lưu: “9" in page.content.decode()
    reading.refresh_from_db()
    assert reading.value == 9
    client.post(url, clash | {"original": page.context["original"]})
    reading.refresh_from_db()
    assert reading.value == 7


def test_fixing_the_value_keeps_the_seconds(client: Client, hall: Hall) -> None:
    moment = START + timedelta(seconds=42)
    reading = read(hall.meter, 5, hall.staff, at=moment)
    client.force_login(hall.keeper)
    client.post(f"/meters/readings/{reading.pk}/", {"read_at": AT, "value": "6"})
    reading.refresh_from_db()
    assert (reading.value, reading.read_at) == (6, moment)


def test_legacy_duplicate_can_still_be_turned_off(client: Client, hall: Hall) -> None:
    twin = make_meter(hall.machine, "Giờ chạy")
    client.force_login(hall.staff)
    url = f"/meters/{twin.pk}/edit/"
    data = {"name": "Giờ chạy", "uom": twin.uom_id, "asset": hall.machine.pk}
    assert client.post(url, data)["Location"] == f"/meters/{twin.pk}/"
    twin.refresh_from_db()
    assert not twin.enabled
    client.post(url, data | {"name": "Giờ chạy 2"})
    assert "cùng tên" in client.post(url, data).content.decode()


def test_reading_carries_the_new_values(hall: Hall) -> None:
    """Phase 8 xét ngưỡng ngay sau khi ghi, trên chính `reading.meter`."""
    read(hall.meter, 5, hall.staff)
    meter = read(hall.meter, 9, hall.staff).meter
    assert (meter.last_value, meter.previous_value, meter.difference) == (9, 5, Decimal(4))


def test_import_locks_every_meter_before_writing(client: Client, hall: Hall) -> None:
    first, second = hall.meter, make_meter(hall.machine, "Độ rung")
    client.force_login(hall.staff)
    text = (
        "Tài sản;Tên thông số;Ngày đọc;Giá trị\n"
        "MN-01;Độ rung;02-12-2026;1\nMN-01;Giờ chạy;02-12-2026;2\n"
    )
    token = upload(client, "meter-readings", text).context["token"]
    with CaptureQueriesContext(connection) as queries:
        confirm(client, "meter-readings", text, token)
    table = f'"{Meter._meta.db_table}"'
    locks = [q["sql"] for q in queries if "FOR UPDATE" in q["sql"] and table in q["sql"]]
    assert (
        f"IN ({first.pk}, {second.pk})" in locks[0] or f"IN ({second.pk}, {first.pk})" in locks[0]
    )
    assert MeterReading.objects.count() == 2
