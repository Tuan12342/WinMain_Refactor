from __future__ import annotations

from decimal import Decimal

import pytest
from django.test import Client

from apps.meters.forms import MeterForm, ReadingImportForm
from apps.meters.models import Meter, MeterReading
from apps.meters.services import update_meter
from tests.factories import UserFactory, make_asset
from tests.scoping import assert_form_rejects_foreign_ids, assert_url_isolated

from .conftest import Hall, grant, last_of, read

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-050")]
AT = "2026-12-02T08:00"


def detail(meter: Meter) -> str:
    return f"/meters/{meter.pk}/"


@pytest.mark.fr("FR-001")
def test_pages_are_isolated(client: Client, hall: Hall) -> None:
    own, foreign = read(hall.meter, 1, hall.staff), None
    foreign = MeterReading.objects.create(
        meter=hall.foreign_meter, read_at=own.read_at, value=1, difference=0
    )
    for path in ("", "edit/", "delete/"):
        assert_url_isolated(
            client, hall.keeper, detail(hall.meter) + path, detail(hall.foreign_meter) + path
        )
    for path in ("", "delete/"):
        assert_url_isolated(
            client,
            hall.keeper,
            f"/meters/readings/{own.pk}/{path}",
            f"/meters/readings/{foreign.pk}/{path}",
        )
    assert client.get(f"/meters/readings/{own.pk}/show/").status_code == 302
    assert client.get(f"/meters/readings/{foreign.pk}/show/").status_code == 404
    entry = "/meters/entry/{}/"
    assert_url_isolated(
        client, hall.staff, entry.format(hall.machine.pk), entry.format(hall.foreign.pk)
    )
    for form in (MeterForm, ReadingImportForm):
        assert_form_rejects_foreign_ids(
            lambda data, form=form: form(data, user=hall.staff),  # type: ignore[misc]
            {type(hall.foreign): hall.foreign},
        )


def test_create_from_asset_then_quick_update(client: Client, hall: Hall) -> None:
    client.force_login(hall.staff)
    page = client.get(f"/meters/new/?asset={hall.machine.pk}")
    assert page.context["form"].initial["asset"] == hall.machine
    assert client.get(f"/meters/new/?asset={hall.foreign.pk}").context["form"].initial == {
        "asset": None
    }
    data = {"asset": hall.machine.pk, "name": "Độ rung", "uom": hall.meter.uom_id, "enabled": "on"}
    created = client.post("/meters/new/", data)
    meter = Meter.objects.get(name="Độ rung")
    assert created["Location"] == detail(meter)
    assert "cùng tên" in client.post("/meters/new/", data).content.decode()

    done = client.post(detail(meter), {"read_at": AT, "value": "2.5", "notes": ""}, follow=True)
    assert "Đã ghi 2.5 Giờ." in done.content.decode()
    assert last_of(meter) == (Decimal("2.5"), None, 0)
    wrong = client.post(detail(meter), {"read_at": AT, "value": "abc"})
    assert set(wrong.context["form"].errors) == {"value"}


def test_who_may_do_what(client: Client, hall: Hall) -> None:
    """Nhân viên tài sản nhập thêm; chỉ `meter_entry` sửa, xoá lần đọc và xoá thông số."""
    reading = read(hall.meter, 1, hall.staff)
    data = {"read_at": AT, "value": "3"}
    row = f"/meters/readings/{reading.pk}/"
    entry = f"/meters/entry/{hall.machine.pk}/"
    allowed = {
        hall.guest: set(),
        hall.staff: {"add", "entry", "edit"},
        hall.keeper: {"add", "entry", "edit", "fix", "fix-delete", "delete"},
    }
    for user, expected in allowed.items():
        client.force_login(user)
        answers = {
            "add": client.post(detail(hall.meter), data),
            "entry": client.get(entry),
            "edit": client.get(f"{detail(hall.meter)}edit/"),
            "fix": client.get(row),
            "fix-delete": client.get(f"{row}delete/"),
            "delete": client.get(f"{detail(hall.meter)}delete/"),
        }
        assert {name for name, reply in answers.items() if reply.status_code != 403} == expected
        body = client.get(detail(hall.meter)).content.decode()
        assert ("Cập nhật nhanh" in body) == ("add" in expected)
        assert (row in body) == ("fix" in expected)
    client.force_login(UserFactory.create())
    assert client.get(detail(hall.meter)).status_code == 403


def test_disabled_meter_page(client: Client, hall: Hall) -> None:
    update_meter(hall.meter, by=hall.staff, enabled=False)
    client.force_login(hall.staff)
    page = client.get(detail(hall.meter))
    assert page.context["form"] is None
    assert "đang tắt nên không nhận" in page.content.decode()
    refused = client.post(detail(hall.meter), {"read_at": AT, "value": "3"})
    assert "đang tắt nên không nhận lần đọc mới" in refused.content.decode()
    assert not MeterReading.objects.exists()
    assert (
        "Không có thông số nào" in client.get(f"/meters/entry/{hall.machine.pk}/").content.decode()
    )


def test_fix_and_delete_reading(client: Client, hall: Hall) -> None:
    first, second = read(hall.meter, 10, hall.staff), read(hall.meter, 30, hall.staff, day=1)
    client.force_login(hall.keeper)
    url = f"/meters/readings/{first.pk}/"
    assert client.get(url).context["form"]["value"].value() == 10
    assert client.post(url, {"read_at": AT, "value": ""}).status_code == 200
    assert client.post(url, {"read_at": AT, "value": "20"})["Location"] == (
        f"{detail(hall.meter)}?page=1#reading-{first.pk}"
    )
    second.refresh_from_db()
    assert second.difference == 10
    client.post(f"{url}delete/")
    second.refresh_from_db()
    assert second.difference == 0
    blocked = client.post(f"{detail(hall.meter)}delete/")
    assert blocked.status_code == 409
    client.post(f"/meters/readings/{second.pk}/delete/")
    assert client.post(f"{detail(hall.meter)}delete/")["Location"] == "/lists/meters/"


def test_edit_meter_with_readings_locks_its_asset(client: Client, hall: Hall) -> None:
    read(hall.meter, 1, hall.staff)
    other = make_asset("Máy sấy", hall.site_a.root)
    client.force_login(hall.staff)
    data = {"asset": other.pk, "name": "Giờ máy", "uom": hall.meter.uom_id}
    client.post(f"{detail(hall.meter)}edit/", data)
    hall.meter.refresh_from_db()
    assert (hall.meter.asset, hall.meter.name, hall.meter.enabled) == (
        hall.machine,
        "Giờ máy",
        False,
    )


def test_asset_tab_shows_meters(client: Client, hall: Hall) -> None:
    read(hall.meter, 1234.5, hall.staff)
    url = f"/assets/{hall.machine.pk}/tabs/events/"
    entry = f"/meters/entry/{hall.machine.pk}/"
    client.force_login(hall.staff)
    body = client.get(url).content.decode()
    assert "1,234.5" in body
    assert entry in body
    client.force_login(hall.guest)
    body = client.get(url).content.decode()
    assert "Giờ chạy" in body
    assert entry not in body
    viewer = grant(UserFactory.create(), "view_asset")
    hall.site_a.users.add(viewer)
    client.force_login(viewer)
    body = client.get(url).content.decode()
    assert "Giờ chạy" not in body
    assert "không có quyền xem thông số" in body
