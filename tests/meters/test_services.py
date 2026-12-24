from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.assets.services import delete_asset
from apps.catalogs.models import Uom
from apps.core.models import ChangeLog, Comment
from apps.meters.models import Meter, MeterReading
from apps.meters.services import (
    create_meter,
    delete_meter,
    delete_reading,
    record_reading,
    update_meter,
    update_reading,
)
from tests.factories import make_asset, make_meter, make_work_order

from .conftest import START, Hall, differences, last_of, read

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-050")]
LEGACY = (50, 95, 120, 210, 310, 320)


def test_readings_match_legacy_sequence(hall: Hall) -> None:
    """Chuỗi đã nhập thử trên site cũ."""
    for day, value in enumerate(LEGACY):
        read(hall.meter, value, hall.staff, day=day)
    assert differences(hall.meter) == [0, 45, 25, 90, 100, 10]
    assert last_of(hall.meter) == (320, 310, 10)
    assert hall.meter.last_read_at == START + timedelta(days=5)
    assert hall.meter.previous_read_at == START + timedelta(days=4)


def test_first_reading(hall: Hall) -> None:
    first = read(hall.meter, "12.345", hall.staff, notes="Ca sáng")
    assert last_of(hall.meter) == (Decimal("12.345"), None, 0)
    assert (first.created_by, first.notes) == (hall.staff, "Ca sáng")


def test_backdated_reading_becomes_last(hall: Hall) -> None:
    """Thứ tự là lúc nhập, không phải ngày đọc."""
    read(hall.meter, 95, hall.staff, day=5)
    read(hall.meter, 120, hall.staff, day=2)
    assert last_of(hall.meter) == (120, 95, 25)
    assert hall.meter.last_read_at == START + timedelta(days=2)


def test_disabled_meter_rejects_reading(hall: Hall) -> None:
    stale = Meter.objects.get(pk=hall.meter.pk)
    update_meter(hall.meter, by=hall.staff, enabled=False)
    with pytest.raises(ValidationError, match="đang tắt"):
        read(stale, 1, hall.staff)
    assert not MeterReading.objects.exists()


def test_other_site_and_bad_values_are_refused(hall: Hall) -> None:
    with pytest.raises(ValidationError, match="ngoài Site"):
        read(hall.foreign_meter, 1, hall.staff)
    with pytest.raises(ValidationError):
        read(hall.meter, "1.2345", hall.staff)
    with pytest.raises(ValidationError):
        record_reading(hall.meter, value=Decimal(1), read_at=START, notes="x" * 256, by=hall.staff)
    assert last_of(hall.meter) == (None, None, None)


def test_edit_reading_recomputes_following(hall: Hall) -> None:
    rows = [read(hall.meter, value, hall.staff, day=day) for day, value in enumerate(LEGACY)]
    changed = update_reading(rows[2], value=Decimal(130), read_at=START, notes="", by=hall.keeper)
    assert differences(hall.meter) == [0, 45, 35, 80, 100, 10]
    assert (changed.difference, changed.created_by, changed.updated_by) == (
        35,
        hall.staff,
        hall.keeper,
    )
    update_reading(rows[5], value=Decimal(330), read_at=START, notes="", by=hall.keeper)
    assert last_of(hall.meter) == (330, 310, 20)
    assert hall.meter.last_read_at == START
    update_reading(rows[0], value=Decimal(40), read_at=START, notes="", by=hall.keeper)
    assert differences(hall.meter)[:2] == [0, 55]


@pytest.mark.parametrize(
    ("index", "expected", "last"),
    [
        (0, [0, 25, 90, 100, 10], (320, 310, 10)),
        (2, [0, 45, 115, 100, 10], (320, 310, 10)),
        (5, [0, 45, 25, 90, 100], (310, 210, 100)),
    ],
)
def test_delete_reading_recomputes(
    hall: Hall, index: int, expected: list[int], last: tuple[int, ...]
) -> None:
    rows = [read(hall.meter, value, hall.staff, day=day) for day, value in enumerate(LEGACY)]
    delete_reading(rows[index], by=hall.keeper)
    assert differences(hall.meter) == expected
    assert last_of(hall.meter) == last
    with pytest.raises(ValidationError, match="vừa bị xoá"):
        delete_reading(rows[index], by=hall.keeper)


def test_deleting_the_only_reading_empties_the_meter(hall: Hall) -> None:
    delete_reading(read(hall.meter, 5, hall.staff), by=hall.keeper)
    assert last_of(hall.meter) == (None, None, None)
    assert hall.meter.last_read_at is None


def test_work_order_survives_deleted_reading(hall: Hall) -> None:
    reading = read(hall.meter, 5, hall.staff)
    order = make_work_order(hall.machine, source_reading=reading, meter_at_generation=5)
    delete_reading(reading, by=hall.keeper)
    order.refresh_from_db()
    assert order.source_reading is None
    assert order.meter_at_generation == 5


def test_corrections_are_logged(hall: Hall) -> None:
    reading = read(hall.meter, 5, hall.staff)
    update_reading(reading, value=Decimal(6), read_at=START, notes="", by=hall.keeper)
    update_reading(reading, value=Decimal(6), read_at=START, notes="", by=hall.keeper)
    delete_reading(reading, by=hall.keeper)
    logs = ChangeLog.objects.for_object(hall.meter).order_by("pk")
    assert [(log.old_value, log.new_value) for log in logs] == [
        ("5 lúc 01-12-2026 08:00", "6 lúc 01-12-2026 08:00"),
        ("6 lúc 01-12-2026 08:00", ""),
    ]


def test_meter_names_are_unique_per_asset(hall: Hall) -> None:
    uom = hall.meter.uom
    with pytest.raises(ValidationError, match="cùng tên"):
        create_meter(asset=hall.machine, name="GIỜ CHẠY", uom=uom, by=hall.staff)
    other = create_meter(asset=hall.machine, name="Độ rung", uom=uom, by=hall.staff)
    with pytest.raises(ValidationError, match="cùng tên"):
        update_meter(other, name="Giờ chạy", by=hall.staff)
    with pytest.raises(ValidationError, match="ngoài Site"):
        create_meter(asset=hall.foreign, name="Độ rung", uom=uom, by=hall.staff)


def test_editing_a_meter_keeps_newer_values(hall: Hall) -> None:
    """Form mở từ trước khi có lần đọc không được ghi đè giá trị cuối."""
    opened = Meter.objects.get(pk=hall.meter.pk)
    version = opened.updated_at
    read(hall.meter, 50, hall.staff)
    hall.meter.refresh_from_db()
    assert hall.meter.updated_at == version
    update_meter(opened, name="Giờ máy", by=hall.staff)
    assert last_of(hall.meter) == (50, None, 0)
    assert ChangeLog.objects.for_object(hall.meter).get().new_value == "Giờ máy"


def test_asset_and_unit_of_a_read_meter_are_fixed(hall: Hall) -> None:
    other = make_asset("Máy sấy", hall.site_a.root)
    update_meter(hall.meter, asset=other, by=hall.staff)
    read(hall.meter, 1, hall.staff)
    with pytest.raises(ValidationError, match="không đổi tài sản"):
        update_meter(hall.meter, asset=hall.machine, by=hall.staff)
    unit = Uom.objects.create(name="Phút")
    with pytest.raises(ValidationError, match="đơn vị tính"):
        update_meter(hall.meter, uom=unit, by=hall.staff)
    unread = make_meter(hall.machine, "Độ rung")
    assert update_meter(unread, uom=unit, by=hall.staff).uom == unit


def test_delete_meter_and_asset(hall: Hall, admin: object) -> None:
    unused = make_meter(hall.machine, "Nhập nhầm")
    Comment.objects.create(target=unused, author=hall.staff, body="Nhầm", created_at=timezone.now())
    delete_meter(unused, by=hall.keeper)
    assert not Comment.objects.exists()
    read(hall.meter, 1, hall.staff)
    with pytest.raises(ValidationError, match="Đã có lần đọc"):
        delete_meter(hall.meter, by=hall.keeper)
    with pytest.raises(ValidationError, match="Đã có thông số"):
        delete_asset(hall.machine, by=hall.staff)
