from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import Client

from apps.accounts.models import User
from apps.assets.models import Asset, Site
from tests.factories import UserFactory, grant_role, make_asset, make_site
from tests.scoping import assert_url_isolated, make_two_sites
from tests.urls import all_view_names

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-002")]
SITES = "/assets/sites/"


def make_scoped_editor() -> User:
    """Sửa được Site nhưng không có quyền thấy mọi Site."""
    editor = UserFactory.create()
    editor.user_permissions.add(Permission.objects.get(codename="change_site"))
    return grant_role(editor, "asset_guest")


@pytest.fixture
def no_site(db: None) -> Site:
    return Site.objects.get(is_system=True)


def test_no_site_is_immutable(client: Client, admin: User, user: User, no_site: Site) -> None:
    root = make_asset("Xưởng A")
    for field, value in (("name", "Khác"), ("root", root)):
        site = Site.objects.get(pk=no_site.pk)
        setattr(site, field, value)
        with pytest.raises(ValidationError):
            site.save()

    # Qua màn hình: gán người được, còn tên và gốc gửi kèm thì bị bỏ qua.
    client.force_login(admin)
    data = {"name": "Khác", "root": root.pk, "users": [user.pk]}
    assert client.post(f"{SITES}{no_site.pk}/", data).status_code == 302
    no_site.refresh_from_db()
    assert (no_site.name, no_site.root) == ("No Site", None)
    assert list(no_site.users.all()) == [user]


def test_site_cannot_be_deleted(no_site: Site) -> None:
    site = make_site("Site A", None)
    for deletable in (site, no_site, Site.objects.all()):
        with pytest.raises(ValidationError):
            deletable.delete()
    assert Site.objects.count() == 2
    assert not [name for name in all_view_names() if "site" in name and "delete" in name]


def test_root_asset_in_use_is_protected() -> None:
    root = make_asset("Xưởng A")
    make_site("Site A", root)
    with pytest.raises(ProtectedError):
        Asset.objects.filter(pk=root.pk).delete()


def test_admin_creates_and_edits_site(client: Client, admin: User, user: User) -> None:
    root, other = make_asset("Xưởng A"), make_asset("Xưởng B")
    client.force_login(admin)
    data = {"name": "Site A", "root": root.pk, "users": [user.pk]}
    assert client.post(f"{SITES}new/", data).status_code == 302
    site = Site.objects.get(name="Site A")
    assert (site.root, site.created_by, list(site.users.all())) == (root, admin, [user])

    client.post(f"{SITES}{site.pk}/", {"name": "Site A", "root": other.pk})
    site.refresh_from_db()
    assert site.root == other
    assert not site.users.exists()

    page = client.get(SITES).content.decode()
    assert "Site A" in page
    assert "Xưởng B" in page


def test_duplicate_site_name_is_rejected(client: Client, admin: User) -> None:
    make_site("Site A", None)
    client.force_login(admin)
    response = client.post(f"{SITES}new/", {"name": "Site A"})
    assert response.status_code == 200
    assert "name" in response.context["form"].errors


@pytest.mark.usefixtures("roles")
def test_asset_role_cannot_open_site_screens(client: Client) -> None:
    viewer = grant_role(UserFactory.create(), "asset_manager")
    own = make_site("Site A", make_asset("Xưởng A"), viewer)
    client.force_login(viewer)
    for path in ("", f"{own.pk}/", "new/"):
        assert client.get(f"{SITES}{path}").status_code == 403


@pytest.mark.usefixtures("roles")
def test_scoped_editor_sees_only_assigned_sites(client: Client) -> None:
    editor = make_scoped_editor()
    make_site("Site A", make_asset("Xưởng A"), editor)
    make_site("Site B", make_asset("Xưởng B"))
    client.force_login(editor)
    page = client.get(SITES).content.decode()
    assert "Xưởng A" in page
    assert "Site B" not in page
    assert "Xưởng B" not in page


@pytest.mark.fr("FR-001")
def test_scoped_editor_cannot_reach_foreign_site(client: Client) -> None:
    """Người có quyền sửa nhưng không thấy mọi Site: lớp phạm vi vẫn chặn."""
    sites = make_two_sites()
    sites.user_a.user_permissions.add(Permission.objects.get(codename="change_site"))
    own_url, foreign_url = f"{SITES}{sites.site_a.pk}/", f"{SITES}{sites.site_b.pk}/"
    assert_url_isolated(client, sites.user_a, own_url, foreign_url)

    response = client.post(own_url, {"name": "Site A", "root": sites.site_b.root_id})
    assert "root" in response.context["form"].errors


@pytest.mark.usefixtures("roles")
def test_user_count_counts_every_member_for_scoped_editor(client: Client) -> None:
    editor = make_scoped_editor()
    make_site("Site A", make_asset("Xưởng A"), editor, UserFactory.create(), UserFactory.create())
    client.force_login(editor)
    cells = client.get(SITES).context["rows"][0].cells
    assert cells[-1].value == 3
