"""Nhập nhiều thông số của một tài sản một lượt."""

from __future__ import annotations

from typing import Any

import pytest
from django.test import Client

from apps.meters.models import Meter, MeterReading
from tests.factories import make_meter

from .conftest import Hall, last_of

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-050")]
AT = "2026-12-02T08:00"


def entry_data(values: dict[Meter, str], **extra: str) -> dict[str, Any]:
    return {"read_at": AT} | {f"value_{m.pk}": v for m, v in values.items()} | extra


def test_enter_many_meters_at_once(client: Client, hall: Hall) -> None:
    shake, heat = make_meter(hall.machine, "Độ rung"), make_meter(hall.machine, "Nhiệt độ")
    make_meter(hall.machine, "Đã bỏ", enabled=False)
    url = f"/meters/entry/{hall.machine.pk}/"
    client.force_login(hall.staff)
    assert "Đã bỏ" not in client.get(url).content.decode()
    data = entry_data({hall.meter: "50", shake: "", heat: "61.5"}, **{f"notes_{heat.pk}": "Nóng"})
    assert "Đã ghi 2 lần đọc" in client.post(url, data, follow=True).content.decode()
    assert last_of(hall.meter)[0] == 50
    assert heat.readings.get().notes == "Nóng"
    assert not shake.readings.exists()

    assert "ít nhất một thông số" in client.post(url, entry_data({})).content.decode()
    noted = client.post(url, entry_data({}, **{f"notes_{shake.pk}": "Quên"}))
    assert set(noted.context["form"].errors) == {f"value_{shake.pk}"}
    mixed = client.post(url, entry_data({hall.meter: "60", shake: "x"}))
    assert set(mixed.context["form"].errors) == {f"value_{shake.pk}"}
    assert MeterReading.objects.count() == 2


def test_entry_is_all_or_nothing(
    client: Client, hall: Hall, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Thông số bị tắt sau khi form đã kiểm xong: không ghi cả các dòng khác."""
    shake = make_meter(hall.machine, "Độ rung")
    from apps.meters import forms

    def turn_off_first(pks: Any) -> None:
        Meter.objects.filter(pk=shake.pk).update(enabled=False)

    monkeypatch.setattr(forms, "lock_meters", turn_off_first)
    client.force_login(hall.staff)
    data = entry_data({hall.meter: "50", shake: "3"})
    page = client.post(f"/meters/entry/{hall.machine.pk}/", data)
    assert "đang tắt" in page.context["form"].errors[f"value_{shake.pk}"][0]
    assert not MeterReading.objects.exists()


def test_meter_turned_off_after_the_page_opened(client: Client, hall: Hall) -> None:
    """Không được âm thầm bỏ giá trị người dùng đã gõ; thông số Site khác cũng xử lý như vậy."""
    off = make_meter(hall.machine, "Độ rung", enabled=False)
    client.force_login(hall.staff)
    url = f"/meters/entry/{hall.machine.pk}/"
    for other in (off, hall.foreign_meter):
        page = client.post(url, entry_data({hall.meter: "50", other: "3"}))
        assert "Chưa ghi giá trị nào" in page.content.decode()
        assert page.context["form"][f"value_{hall.meter.pk}"].value() == "50"
        assert not MeterReading.objects.exists()
