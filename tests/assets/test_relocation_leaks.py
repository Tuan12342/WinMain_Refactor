"""Sau khi tài sản đổi Site, người ở Site mới không được đọc tên của Site cũ."""

from __future__ import annotations

from io import BytesIO
from typing import Any
from zipfile import ZipFile

import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.assets.models import Asset, LocationHistory, Project
from apps.assets.relocation import relocate
from apps.assets.services import delete_asset
from apps.core.models import ChangeLog
from tests.factories import UserFactory, make_asset, make_work_order
from tests.scoping import TwoSites, make_two_sites, root_of

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-014")]


def move(asset: Asset, target: Asset, by: User) -> LocationHistory:
    return relocate(
        asset,
        target=target,
        location_code=None,
        moved_at=timezone.now(),
        responsible=None,
        reason="",
        by=by,
    )


def renamed_sites() -> tuple[TwoSites, Asset]:
    """Tên gốc Site A đủ lạ để tìm trong trang; trả kèm một máy nằm trong đó."""
    sites = make_two_sites()
    root = root_of(sites.site_a)
    Asset.objects.filter(pk=root.pk).update(name="KHU-MAT", full_name="KHU-MAT")
    root.refresh_from_db()
    return sites, make_asset("Máy chuyển", root)


def sheet_text(client: Client, key: str) -> str:
    response: Any = client.get(f"/lists/{key}/export/")
    assert response.status_code == 200
    with ZipFile(BytesIO(b"".join(response.streaming_content))) as book:
        return book.read("xl/worksheets/sheet1.xml").decode()


def test_moved_asset_pages_hide_the_old_site(client: Client, admin: User) -> None:
    sites, machine = renamed_sites()
    move(machine, root_of(sites.site_b), admin)
    client.force_login(sites.user_b)
    for url in (
        f"/assets/{machine.pk}/",
        f"/assets/{machine.pk}/tabs/history/",
        "/lists/asset-moves/?view=list",
        "/lists/asset-moves/?view=list&group=asset",
        f"/chatter/asset/{machine.pk}/?all=1",
    ):
        page = client.get(url)
        assert page.status_code == 200, url
        assert "KHU-MAT" not in page.content.decode(), url
    exported = sheet_text(client, "asset-moves")
    assert "ngoài Site của bạn" in exported
    assert "KHU-MAT" not in exported


def test_old_place_moving_later_does_not_reveal_its_old_path(client: Client, admin: User) -> None:
    """Máy rời kho của Site A, sau đó chính cái kho cũng sang Site B."""
    sites, machine = renamed_sites()
    store = make_asset("Kho", root_of(sites.site_a))
    move(machine, store, admin)
    move(machine, root_of(sites.site_b), admin)
    move(store, root_of(sites.site_b), admin)
    client.force_login(sites.user_b)
    page = client.get(f"/assets/{machine.pk}/tabs/history/").content.decode()
    assert "KHU-MAT" not in page


def test_work_order_does_not_carry_old_site_project(client: Client, admin: User) -> None:
    sites, machine = renamed_sites()
    project = Project.objects.create(name="DỰ-ÁN-MẬT", site=sites.site_a)
    order = make_work_order(machine, project=project)
    move(machine, root_of(sites.site_b), admin)
    client.force_login(sites.user_b)
    for url in (
        reverse("workorders:detail", args=[order.pk]),
        "/lists/work-orders/?view=list",
    ):
        page = client.get(url)
        assert page.status_code == 200, url
        assert "DỰ-ÁN-MẬT" not in page.content.decode(), url


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize(
    "query",
    [
        "assets/?view=list&parent={}",
        "asset-moves/?view=list&asset={}",
        "asset-parts/?view=list&asset={}",
    ],
)
def test_foreign_id_in_filter_shows_no_name(client: Client, query: str) -> None:
    sites, machine = renamed_sites()
    client.force_login(sites.user_b)
    for pk in (root_of(sites.site_a).pk, machine.pk):
        page = client.get("/lists/" + query.format(pk))
        assert page.status_code == 200
        body = page.content.decode()
        assert "KHU-MAT" not in body
        assert "Máy chuyển" not in body


def test_relocating_a_deleted_asset_is_refused(admin: User) -> None:
    root = make_asset("Xưởng")
    machine, shelf = make_asset("Máy", root), make_asset("Kho", root)
    stale_machine = Asset.objects.get(pk=machine.pk)
    stale_shelf = Asset.objects.get(pk=shelf.pk)
    delete_asset(machine, by=admin)
    with pytest.raises(ValidationError, match="không còn"):
        move(stale_machine, shelf, admin)
    other = make_asset("Quạt", root)
    delete_asset(shelf, by=admin)
    with pytest.raises(ValidationError, match="Vị trí đích không còn"):
        move(other, stale_shelf, admin)
    assert not any(Asset.objects.find_problems())


def test_site_user_cannot_move_their_own_site_root(admin: User) -> None:
    sites, machine = renamed_sites()
    root = root_of(sites.site_a)
    for target in (root, machine, root_of(sites.site_b)):
        with pytest.raises(ValidationError):
            move(root, target, sites.user_a)
    assert not LocationHistory.objects.exists()


def test_place_and_asset_moving_together_do_not_reveal_the_old_path(
    client: Client, admin: User
) -> None:
    """Máy vào kho khi cả hai còn ở Site A, rồi cả kho sang Site B."""
    sites, machine = renamed_sites()
    store = make_asset("Kho", root_of(sites.site_a))
    move(machine, store, admin)
    move(store, root_of(sites.site_b), admin)
    client.force_login(sites.user_b)
    page = client.get(f"/assets/{machine.pk}/tabs/history/").content.decode()
    assert "Xưởng B / Kho" in page
    assert "KHU-MAT" not in page


def test_old_order_log_is_redacted_only_for_other_sites(client: Client, admin: User) -> None:
    sites, machine = renamed_sites()
    order = make_work_order(machine)
    ChangeLog.objects.create(
        target=order,
        field="asset",
        label="Tài sản",
        old_value="KHU-MAT / Máy cũ",
        new_value=machine.full_name,
        changed_by=admin,
    )
    url = reverse("workorders:detail", args=[order.pk])
    client.force_login(sites.user_a)
    assert "KHU-MAT / Máy cũ" in client.get(url).content.decode()
    move(machine, root_of(sites.site_b), admin)
    client.force_login(sites.user_b)
    page = client.get(url).content.decode()
    assert "KHU-MAT" not in page
    assert "thuộc Site khác" in page
    client.force_login(UserFactory.create(is_superuser=True))
    assert "KHU-MAT / Máy cũ" in client.get(url).content.decode()


def test_project_stays_when_it_still_fits(admin: User) -> None:
    sites, machine = renamed_sites()
    root = root_of(sites.site_a)
    project = Project.objects.create(name="Đại tu", site=sites.site_a)
    order = make_work_order(machine, project=project)
    move(machine, make_asset("Kho", root), admin)
    order.refresh_from_db()
    assert order.project == project
    before = order.updated_at
    move(machine, root_of(sites.site_b), admin)
    order.refresh_from_db()
    assert order.project is None
    assert order.updated_at > before
