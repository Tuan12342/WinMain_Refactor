"""Giá trị và ngày ở hai đầu giới hạn: báo lỗi trong form, không trả lỗi 500."""

from __future__ import annotations

from decimal import Decimal

import pytest
from django.test import Client

from apps.meters.models import MeterReading
from apps.meters.services import delete_reading, update_reading

from .conftest import START, Hall, differences, read

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-050")]
BIGGEST = Decimal("99999999999999.999")


def test_difference_of_the_two_extremes_fits(hall: Hall) -> None:
    first, middle, last = (read(hall.meter, v, hall.staff) for v in (BIGGEST, 0, -BIGGEST))
    delete_reading(middle, by=hall.keeper)
    last.refresh_from_db()
    assert last.difference == -2 * BIGGEST
    update_reading(first, value=-BIGGEST, read_at=START, notes="", by=hall.keeper)
    assert differences(hall.meter) == [0, 0]


@pytest.mark.parametrize(
    ("field", "text"),
    [
        ("value", "100000000000000"),
        ("value", "NaN"),
        ("value", "1e999"),
        ("read_at", "0001-01-01T00:00"),
        ("read_at", "9999-12-31T23:59"),
        ("read_at", "9999-12-31T23:59-12:00"),
        ("read_at", "2201-01-01T00:00"),
    ],
)
def test_out_of_range_input_is_refused(client: Client, hall: Hall, field: str, text: str) -> None:
    client.force_login(hall.staff)
    data = {"read_at": "2026-12-02T08:00", "value": "1"} | {field: text}
    page = client.post(f"/meters/{hall.meter.pk}/", data)
    assert page.status_code == 200
    assert set(page.context["form"].errors) == {field}
    many = {"read_at": data["read_at"], f"value_{hall.meter.pk}": data["value"]}
    page = client.post(f"/meters/entry/{hall.machine.pk}/", many)
    expected = "read_at" if field == "read_at" else f"value_{hall.meter.pk}"
    assert expected in page.context["form"].errors
    assert not MeterReading.objects.exists()
