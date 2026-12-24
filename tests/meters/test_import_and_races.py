from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from io import StringIO

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client

from apps.accounts.models import User
from apps.assets.models import Asset
from apps.assets.relocation import relocate
from apps.meters.forms import EntryForm
from apps.meters.models import Meter, MeterReading
from apps.meters.services import lock_meters
from tests.assets.races import overlap
from tests.core.test_imports import confirm, upload
from tests.factories import UserFactory, grant_role, make_asset, make_meter, make_site

from .conftest import START, Hall, differences, last_of, read

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-050")]
two_connections = pytest.mark.django_db(transaction=True, serialized_rollback=True)
HEAD = "Tài sản;Tên thông số;Ngày đọc;Giá trị;Ghi chú\n"


def test_import_readings(client: Client, hall: Hall) -> None:
    make_meter(hall.machine, "Độ rung")
    client.force_login(hall.staff)
    text = (
        f"{HEAD}MN-01;Giờ chạy;02-12-2026 08:00;50;\n"
        "Xưởng Clinker / Máy nghiền;giờ chạy;01-12-2026;95;Ghi bù\nMN-01;Độ rung;02-12-2026;2.5;\n"
    )
    assert "3 dòng hợp lệ" in upload(client, "meter-readings", text).content.decode()
    assert confirm(client, "meter-readings", text)["Location"] == "/lists/meter-readings/"
    # Dòng dưới nhập sau nên là giá trị cuối dù ngày đọc sớm hơn.
    assert last_of(hall.meter) == (95, 50, 45)
    assert MeterReading.objects.get(notes="Ghi bù").created_by == hall.staff


def test_import_reports_bad_rows(client: Client, hall: Hall) -> None:
    make_meter(hall.machine, "Đã bỏ", enabled=False)
    make_meter(hall.machine, "GIỜ CHẠY")
    client.force_login(hall.staff)
    rows = {
        "MN-01;Không có;02-12-2026;1;": "không có thông số “Không có”",
        "MN-01;Đã bỏ;02-12-2026;1;": "đang tắt",
        "MN-01;Giờ chạy;02-12-2026;1;": "nhiều thông số",
        "LH-01;Áp suất kín;02-12-2026;1;": "không tìm thấy",
        "MN-01;Giờ chạy;32-12-2026;x;": "Giá trị",
    }
    table = upload(client, "meter-readings", HEAD + "\n".join(rows)).context["table"]
    for row, expected in zip(table.rows, rows.values(), strict=True):
        assert expected in " ".join(row.errors)
    client.force_login(hall.guest)
    assert client.get("/import/meter-readings/").status_code == 403


def test_import_meters(client: Client, hall: Hall) -> None:
    client.force_login(hall.staff)
    text = "Tài sản;Tên thông số;Đơn vị tính\nMN-01;Độ rung;giờ\n"
    assert confirm(client, "meters", text).status_code == 302
    assert Meter.objects.get(name="Độ rung").enabled
    twice = text + "MN-01;Nhiệt độ;Giờ\nMN-01;nhiệt độ;Giờ\n"
    page = confirm(client, "meters", twice.replace("MN-01;Độ rung;giờ\n", ""))
    assert "cùng tên" in page.content.decode()
    assert not Meter.objects.filter(name="Nhiệt độ").exists()


def race_hall() -> tuple[User, Asset, Asset]:
    call_command("sync_roles", stdout=StringIO())
    staff = grant_role(UserFactory.create(), "asset_staff")
    root = make_asset("Xưởng")
    make_site("Site", root, staff)
    return staff, root, make_asset("Máy", root)


@two_connections
def test_two_readings_at_once_chain_correctly() -> None:
    staff, _, machine = race_hall()
    meter = make_meter(machine)
    read(meter, 50, staff)
    steps: list[Callable[[], object]] = [
        lambda value=value: read(meter, value, staff)  # type: ignore[misc]
        for value in (95, 120)
    ]
    assert overlap(*steps) == [None, None]
    assert differences(meter) == [0, 45, 25]
    assert last_of(meter) == (120, 95, 25)


@two_connections
def test_reading_waits_for_the_meter_row() -> None:
    """Không nhờ khoá cây: phiên kia chỉ giữ dòng thông số."""
    staff, _, machine = race_hall()
    meter = make_meter(machine)

    def hold_row() -> None:
        Meter.objects.filter(pk=meter.pk).update(last_value=100)

    assert overlap(hold_row, lambda: read(meter, 130, staff)) == [None, None]
    assert differences(meter) == [30]


@two_connections
def test_reading_waits_for_a_move_to_another_site() -> None:
    staff, _, machine = race_hall()
    admin = grant_role(UserFactory.create(), "admin")
    elsewhere = make_asset("Xưởng khác")
    make_site("Site khác", elsewhere)
    meter = make_meter(machine)

    def move() -> None:
        relocate(
            machine,
            target=elsewhere,
            location_code=None,
            moved_at=START,
            responsible=None,
            reason="",
            by=admin,
        )

    first, second = overlap(move, lambda: read(meter, 1, staff))
    assert first is None
    assert isinstance(second, ValidationError)
    assert not MeterReading.objects.exists()


@two_connections
def test_opposite_orders_do_not_deadlock() -> None:
    """File CSV liệt kê thông số ngược thứ tự với người đang nhập tay."""
    staff, _, machine = race_hall()
    meters = [make_meter(machine, name) for name in ("A", "B")]

    def import_file() -> None:
        lock_meters(meter.pk for meter in meters)
        for meter in reversed(meters):
            read(meter, 10, staff)

    def enter_by_hand() -> None:
        data = {"read_at": "2026-12-02T08:00"} | {f"value_{m.pk}": "20" for m in meters}
        form = EntryForm(data, meters=meters, user=staff)
        assert form.is_valid()
        form.save()

    assert overlap(import_file, enter_by_hand) == [None, None]
    for meter in meters:
        assert last_of(meter) == (Decimal(20), Decimal(10), Decimal(10))
