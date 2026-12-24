from __future__ import annotations

import time
from datetime import timedelta
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.core.lists import timeline
from apps.core.lists.definition import find_list
from apps.core.models import SavedFilter
from apps.meters.models import MeterReading
from tests.factories import make_asset, make_meter

from .conftest import START, Hall, read

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-051")]
POINTS = "/lists/meter-readings/timeline/"
READINGS = "/lists/meter-readings/"


def fill(meter: Any, count: int) -> None:
    MeterReading.objects.bulk_create(
        MeterReading(meter=meter, read_at=START + timedelta(hours=n), value=n, difference=1)
        for n in range(count)
    )


def test_legacy_columns_and_groups() -> None:
    meters, readings = find_list("meters"), find_list("meter-readings")
    assert meters is not None
    assert readings is not None
    assert len(meters.columns) == 9
    assert [group.key for group in meters.group_bys] == ["asset_name", "asset", "name", "last_read"]
    assert [group.key for group in readings.group_bys] == ["meter", "day", "user"]
    assert set(readings.presets) == {"today"}


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize("key", ["meters", "meter-readings"])
def test_lists_are_isolated(client: Client, hall: Hall, key: str) -> None:
    read(hall.meter, 1, hall.staff)
    MeterReading.objects.create(meter=hall.foreign_meter, read_at=START, value=1, difference=0)
    client.force_login(hall.staff)
    definition = find_list(key)
    assert definition is not None
    paths = ["?view=list", "?view=chart"]
    paths += [f"?view=list&group={group.key}" for group in definition.group_bys]
    for path in paths:
        page = client.get(f"/lists/{key}/{path}")
        body = page.content.decode()
        assert page.status_code == 200
        assert "suất kín" not in body
        assert "Lò hơi" not in body
        for node in page.context.get("nodes", []):
            assert node.group.count == 1
            assert "Giờ chạy" in client.get(node.url).content.decode()
    assert client.get("/lookup/meters/?q=").json()["items"] == [
        {"value": str(hall.meter.pk), "text": "Giờ chạy · Máy nghiền"}
    ]


@pytest.mark.fr("FR-001")
def test_chart_points_are_isolated(client: Client, hall: Hall) -> None:
    read(hall.meter, 5, hall.staff)
    MeterReading.objects.create(meter=hall.foreign_meter, read_at=START, value=1, difference=0)
    client.force_login(hall.staff)
    for query in ("", f"?meter={hall.foreign_meter.pk}", f"?meter={hall.meter.pk}"):
        reply = client.get(POINTS + query)
        assert "suất kín" not in reply.content.decode()
        assert [item["name"] for item in reply.json()["series"]] == ["Giờ chạy · Máy nghiền"]
    client.force_login(hall.guest)
    hall.site_a.users.remove(hall.guest)
    assert client.get(POINTS).json()["series"] == []
    assert client.get("/lists/meters/timeline/").status_code == 404


def test_chart_points_follow_time_and_dates(client: Client, hall: Hall) -> None:
    shake = make_meter(hall.machine, "Độ rung", "mm/s")
    read(hall.meter, 10, hall.staff, day=3)
    read(hall.meter, 30, hall.staff, day=1)
    read(shake, "2.125", hall.staff, day=2)
    client.force_login(hall.guest)
    data = client.get(POINTS).json()
    assert data == {
        "measures": ["Giá trị", "Chênh lệch"],
        "series": [
            {
                "name": "Giờ chạy · Máy nghiền",
                "unit": "Giờ",
                "points": [["2026-12-02T08:00:00", 30.0, 20.0], ["2026-12-04T08:00:00", 10.0, 0.0]],
                "limits": [],
            },
            {
                "name": "Độ rung · Máy nghiền",
                "unit": "mm/s",
                "points": [["2026-12-03T08:00:00", 2.125, 0.0]],
                "limits": [],
            },
        ],
        "shown": 3,
        "total": 3,
    }
    later = client.get(f"{POINTS}?date_field=read_at&date_from=2026-12-04").json()
    assert [len(item["points"]) for item in later["series"]] == [1]


def test_newest_points_are_kept(
    client: Client, hall: Hall, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(timeline, "MAX_POINTS", 10)
    fill(hall.meter, 12)
    client.force_login(hall.staff)
    data = client.get(POINTS).json()
    assert (data["shown"], data["total"]) == (10, 12)
    assert [point[1] for point in data["series"][0]["points"]] == list(range(2, 12))


def test_2400_points_under_one_second(client: Client, hall: Hall) -> None:
    fill(hall.meter, 2400)
    client.force_login(hall.staff)
    started = time.perf_counter()
    data = client.get(f"{POINTS}?meter={hall.meter.pk}").json()
    assert time.perf_counter() - started < 1
    assert data["shown"] == 2400


def test_too_many_lines_asks_to_choose(client: Client, hall: Hall) -> None:
    for number in range(timeline.MAX_SERIES + 1):
        read(make_meter(hall.machine, f"Số {number}"), 1, hall.staff)
    client.force_login(hall.staff)
    page = client.get(f"{READINGS}?view=chart")
    assert page.context["timeline_url"] == ""
    assert "tối đa 8 đường" in page.content.decode()
    one = hall.machine.meters.get(name="Số 1")
    chosen = client.get(f"{READINGS}?view=chart&meter={one.pk}")
    assert chosen.context["timeline_url"]


def test_saved_filter_keeps_a_machine_group(client: Client, hall: Hall) -> None:
    shake = make_meter(hall.machine, "Độ rung")
    for meter in (hall.meter, shake):
        read(meter, 1, hall.staff)
    client.force_login(hall.staff)
    query = f"view=chart&meter={hall.meter.pk}&meter={shake.pk}"
    client.post(f"{READINGS}filters/", {"name": "Cụm nghiền", "params": query})
    page = client.get(f"/filters/{SavedFilter.objects.get().pk}/", follow=True)
    assert page.context["state"].view == "chart"
    data = client.get(page.context["timeline_url"]).json()
    assert len(data["series"]) == 2


def test_today_preset_and_day_group(client: Client, hall: Hall) -> None:
    now = timezone.now()
    read(hall.meter, 1, hall.staff, at=now)
    read(hall.meter, 2, hall.staff, at=now - timedelta(days=1))
    read(hall.meter, 3, hall.staff, at=now + timedelta(days=1))
    client.force_login(hall.staff)
    assert client.get(f"{READINGS}?view=list&preset=today").context["total"] == 1
    nodes = client.get(f"{READINGS}?view=list&group=day").context["nodes"]
    assert len(nodes) == 3
    today = f"{timezone.localdate():%d-%m-%Y}"
    assert today in {node.group.label for node in nodes}


def test_only_people_who_entered_are_offered(client: Client, hall: Hall) -> None:
    read(hall.meter, 1, hall.staff)
    client.force_login(hall.guest)
    form = client.get(f"{READINGS}?view=list").context["state"].filterset.form
    assert list(form.fields["created_by"].queryset) == [hall.staff]


@pytest.mark.parametrize("path", ["meters/?view=list", "meter-readings/?view=chart"])
def test_query_count_does_not_grow(client: Client, hall: Hall, path: str) -> None:
    client.force_login(hall.staff)

    def count() -> int:
        with CaptureQueriesContext(connection) as queries:
            assert client.get(f"/lists/{path}").status_code == 200
        return len(queries)

    read(hall.meter, 1, hall.staff)
    before = count()
    for number in range(4):
        read(make_meter(make_asset(f"Máy {number}", hall.site_a.root)), 1, hall.staff)
    assert count() == before
