"""Thông số mẫu cho `seed_demo`: một thông số có 2.400 lần đọc như dữ liệu thật của site cũ."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.accounts.models import User
from apps.assets.models import Asset
from apps.catalogs.models import Uom

from .models import Meter, MeterReading
from .services import refresh_last

MACHINES = 12
LONG_HISTORY = 2400
SHORT_HISTORY = 60
# (tên, đơn vị, giá trị đầu, mức tăng mỗi lần, biên độ dao động)
KINDS = (
    ("Giờ chạy", "Giờ", 1200, 8, 3),
    ("Độ rung", "mm/s", 2, 0, 3),
    ("Nhiệt độ", "°C", 55, 0, 14),
)


def create_meters(by: User) -> int:
    """Phải gọi bên trong transaction. Trả số lần đọc đã tạo."""
    units = {name: Uom.objects.get_or_create(name=name)[0] for _, name, *_ in KINDS}
    machines = Asset.objects.filter(depth=5).order_by("pk")[:MACHINES]
    readings: list[MeterReading] = []
    meters = []
    for number, machine in enumerate(machines):
        for name, unit, start, step, swing in KINDS:
            meter = Meter.objects.create(
                asset=machine, name=name, uom=units[unit], created_by=by, updated_by=by
            )
            meters.append(meter)
            count = LONG_HISTORY if len(meters) == 1 else SHORT_HISTORY
            previous: Decimal | None = None
            for index in range(count):
                wobble = Decimal((index * 7 + number * 3) % (swing * 10)) / 10
                value = start + step * index + wobble
                readings.append(
                    MeterReading(
                        meter=meter,
                        read_at=timezone.now() - timedelta(hours=8 * (count - index)),
                        value=value,
                        difference=0 if previous is None else value - previous,
                        created_by=by,
                        updated_by=by,
                    )
                )
                previous = value
    MeterReading.objects.bulk_create(readings, batch_size=2000)
    for meter in meters:
        refresh_last(meter)
    return len(readings)
