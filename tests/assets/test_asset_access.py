"""Quyền và phạm vi ở mọi URL của tài sản và dòng BOM."""

from __future__ import annotations

from typing import Any

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import AssetEvent, AssetPart, AssetPartner
from apps.catalogs.models import Bom, BomLine, EventType, Part, Partner
from tests.factories import UserFactory, grant_role
from tests.urls import all_view_names, sample_url

from .conftest import Yard

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-001")]
ASSET_PAGES = [n for n in all_view_names() if n.startswith("assets:")]


@pytest.mark.parametrize("name", [*ASSET_PAGES, "core:catalog_lines", "core:catalog_line"])
def test_anonymous_is_sent_to_login(client: Client, name: str) -> None:
    for response in (client.get(sample_url(name)), client.post(sample_url(name), {})):
        assert response.status_code == 302
        assert reverse("accounts:login") in response["Location"]


def test_user_without_permission_gets_403_everywhere(client: Client, yard: Yard) -> None:
    nobody = UserFactory.create()
    yard.site.users.add(nobody)
    client.force_login(nobody)
    paths = [yard.url(p) for p in ("", "relocate/", "delete/", "tabs/parts/", "images/1/")]
    for url in [*paths, yard.url("lines/parts/"), "/assets/tree/", "/assets/new/"]:
        assert client.get(url).status_code == 403, url
    for url in [yard.url(p) for p in ("boms/", "employees/", "lines/events/", "images/1/")]:
        assert client.post(url, {}).status_code == 403, url
    assert client.get(f"/assets/tree/{yard.root.pk}/").status_code == 403


@pytest.mark.parametrize("section", ["parts", "partners", "events"])
def test_line_of_another_asset_cannot_be_touched(client: Client, yard: Yard, section: str) -> None:
    """Ghép id dòng của Site khác vào URL tài sản của mình."""
    part = Part.objects.create(name="VẬT-TƯ-MẬT")
    foreign: dict[str, Any] = {
        "parts": lambda: AssetPart.objects.create(asset=yard.foreign, part=part),
        "partners": lambda: AssetPartner.objects.create(
            asset=yard.foreign, partner=Partner.objects.create(name="ĐỐI-TÁC-MẬT"), role="supplier"
        ),
        "events": lambda: AssetEvent.objects.create(
            asset=yard.foreign,
            event_type=EventType.objects.create(name="SỰ-KIỆN-MẬT"),
            occurred_at=timezone.now(),
        ),
    }
    line = foreign[section]()
    # Quản trị tài sản có đủ quyền sửa, xoá; chỉ còn phạm vi chặn.
    client.force_login(grant_role(yard.staff, "asset_manager", "maintenance_manager"))
    url = yard.url(f"lines/{section}/")
    pages = [
        client.get(f"{url}?edit={line.pk}"),
        client.post(f"{url}{line.pk}/", {"action": "delete"}),
        client.post(f"{url}{line.pk}/", {"line_version": line.updated_at.isoformat()}),
    ]
    for page in pages:
        assert page.status_code == 200
        assert "MẬT" not in page.content.decode()
    assert type(line).objects.filter(pk=line.pk).exists()


def test_stale_asset_line_is_not_overwritten(client: Client, yard: Yard) -> None:
    part = Part.objects.create(name="Vòng bi")
    line = AssetPart.objects.create(asset=yard.machine, part=part, quantity=1)
    old = line.updated_at.isoformat()
    url = yard.url(f"lines/parts/{line.pk}/")
    data = {"part": part.pk, "quantity": 5, "price": 0, "line_version": old}
    assert client.post(url, data).status_code == 200
    page = client.post(url, data | {"quantity": 9}).content.decode()
    assert "vừa được người khác sửa" in page
    line.refresh_from_db()
    assert line.quantity == 5


def test_bom_line_of_another_bom_and_stale_line(client: Client, yard: Yard) -> None:
    part = Part.objects.create(name="Phớt")
    mine, other = Bom.objects.create(name="A"), Bom.objects.create(name="B")
    line = BomLine.objects.create(bom=other, part=part, quantity=1)
    client.force_login(UserFactory.create(is_superuser=True))
    base = f"/catalogs/boms/{mine.pk}/lines/lines/"
    assert client.post(f"{base}{line.pk}/", {"action": "delete"}).status_code == 200
    assert BomLine.objects.filter(pk=line.pk).exists()
    url = f"/catalogs/boms/{other.pk}/lines/lines/{line.pk}/"
    data = {"part": part.pk, "quantity": 4, "price": 0, "line_version": "cu"}
    assert "vừa được người khác sửa" in client.post(url, data).content.decode()
    line.refresh_from_db()
    assert line.quantity == 1


@pytest.mark.fr("FR-015")
def test_cost_is_hidden_without_work_order_permission(client: Client, yard: Yard) -> None:
    """Tab Lịch sử giấu chi phí với người không được xem phiếu; danh sách cũng phải vậy."""

    viewer = grant_role(UserFactory.create(), "asset_guest")
    yard.site.users.add(viewer)
    assert not viewer.has_perm("workorders.view_workorder")
    client.force_login(viewer)
    page = client.get("/lists/assets/?view=list")
    assert page.status_code == 200
    assert "Tổng chi phí" not in page.content.decode()
