from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from django.http import QueryDict
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.assets.models import AssetPart, LocationHistory
from apps.catalogs.models import Part
from apps.core.lists.definition import find_list
from apps.core.lists.state import ListState
from apps.workorders.models import WorkOrderCost
from tests.factories import make_asset, make_work_order

from .conftest import Yard
from .test_services import category

pytestmark = pytest.mark.django_db
ASSET_KEYS = ("assets", "asset-locations", "asset-equipment", "asset-tools")
ALL_KEYS = (*ASSET_KEYS, "asset-parts", "asset-moves")


def names(key: str, user: User, query: str = "") -> set[str]:
    definition = find_list(key)
    assert definition is not None
    items: Any = ListState(definition, user, QueryDict(query)).queryset()
    return set(items.values_list("name", flat=True))


@pytest.mark.fr("FR-010")
def test_each_list_shows_one_class(yard: Yard) -> None:
    make_asset("Kho", yard.root, category=category(1))
    make_asset("Cờ lê", yard.root, category=category(3))
    assert names("asset-locations", yard.staff) == {"Kho"}
    assert names("asset-tools", yard.staff) == {"Cờ lê"}
    assert names("asset-equipment", yard.staff) == {"Xưởng A", "Máy nghiền"}
    assert len(names("assets", yard.staff)) == 4


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize("key", ALL_KEYS)
def test_lists_and_export_are_isolated(client: Client, yard: Yard, key: str) -> None:
    part = Part.objects.create(name="Vòng bi")
    for asset in (yard.machine, yard.foreign):
        AssetPart.objects.create(asset=asset, part=part)
        LocationHistory.objects.create(
            asset=asset, to_asset=asset, to_name="x", moved_at=timezone.now()
        )
    page = client.get(f"/lists/{key}/?view=list")
    assert page.status_code == 200
    assert "Máy bí mật" not in page.content.decode()
    assert client.get(f"/lists/{key}/export/").status_code == 200


@pytest.mark.parametrize("key", ALL_KEYS)
def test_every_group_opens(client: Client, yard: Yard, key: str) -> None:
    yard.machine.warranty_end = date(2026, 12, 31)
    yard.machine.save(update_fields=["warranty_end"])
    LocationHistory.objects.create(
        asset=yard.machine, to_asset=yard.root, to_name="x", moved_at=timezone.now()
    )
    definition = find_list(key)
    assert definition is not None
    for group in definition.group_bys:
        page = client.get(f"/lists/{key}/?view=list&group={group.key}")
        for node in page.context.get("nodes", []):
            assert client.get(node.url).context["rows"].paginator.count == node.group.count


def test_date_only_fields_filter_and_group(client: Client, yard: Yard) -> None:
    """Ngày không có giờ: ngày đầu tháng không được trôi sang tháng trước vì múi giờ."""
    yard.machine.in_service_date = yard.machine.warranty_end = date(2026, 12, 1)
    yard.machine.save(update_fields=["in_service_date", "warranty_end"])
    query = "date_field=in_service_date&date_from={}&date_to={}"
    assert names("assets", yard.staff, query.format("2026-12-01", "2026-12-01")) == {"Máy nghiền"}
    assert not names("assets", yard.staff, query.format("2026-12-02", "2026-12-31"))
    assert not names("assets", yard.staff, query.format("2026-11-01", "2026-11-30"))
    nodes = client.get("/lists/assets/?view=list&group=warranty_end").context["nodes"]
    assert "Tháng 12/2026" in [node.group.label for node in nodes]


def test_warranty_presets(yard: Yard) -> None:
    today = timezone.localdate()
    for name, start, end in (
        ("Còn", today, today),
        ("Hết", today - timedelta(9), today - timedelta(1)),
        ("Chưa tới", today + timedelta(1), today + timedelta(9)),
    ):
        make_asset(name, yard.root, warranty_start=start, warranty_end=end)
    assert names("assets", yard.staff, "preset=in-warranty") == {"Còn"}
    assert names("assets", yard.staff, "preset=out-of-warranty") == {"Hết"}


def test_filters_and_total_cost(client: Client, yard: Yard) -> None:
    make_asset("Cụm", yard.machine)
    assert names("assets", yard.staff, f"parent={yard.root.pk}") == {"Máy nghiền"}
    assert names("assets", yard.staff, "q=sr-9") == {"Máy nghiền"}
    order = make_work_order(yard.machine)
    WorkOrderCost.objects.create(
        work_order=order, name="Thuê", actual_quantity=2, actual_price=1500
    )
    page = client.get("/lists/assets/?view=list&q=sr-9")
    (row,) = page.context["rows"]
    assert (row.total_cost, row.parent_name) == (3000, "Xưởng A")
    assert "/import/assets/" in page.content.decode()


def test_import_returns_to_the_list(client: Client, yard: Yard) -> None:
    page = client.get("/import/assets/")
    assert page.context["back_url"] == "/lists/assets/"
