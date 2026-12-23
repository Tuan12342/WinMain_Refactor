from __future__ import annotations

from typing import Any

import pytest
from django.contrib.auth.models import Group, Permission
from django.test import Client

from apps.accounts.models import User
from tests.factories import PASSWORD, UserFactory, grant_role, make_asset, make_site

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-074")]
USERS = "/accounts/users/"
NEW_PASSWORD = "Xi-Mang-Moi-77"


def form_data(**changes: Any) -> dict[str, Any]:
    base = {"username": "thoxay", "last_name": "Nguyễn", "first_name": "Xây", "is_active": "on"}
    return base | changes


def test_admin_creates_user_with_access(client: Client, admin: User) -> None:
    site = make_site("Site A", make_asset("Xưởng A"))
    client.force_login(admin)
    data = form_data(
        password1=NEW_PASSWORD,
        password2=NEW_PASSWORD,
        maintenance_role="maintenance_staff",
        asset_role="asset_guest",
        extra_permissions=["wo_start"],
        sites=[site.pk],
    )
    assert client.post(f"{USERS}new/", data).status_code == 302
    created = User.objects.get(username="thoxay")
    assert created.must_change_password
    assert created.check_password(NEW_PASSWORD)
    assert created.has_perms(["assets.view_asset", "accounts.wo_start", "assets.view_site"])
    assert not created.has_perm("accounts.wo_open")
    assert set(created.groups.values_list("name", flat=True)) == {
        "Bảo trì / Nhân viên bảo trì",
        "Tài sản / Khách",
    }
    assert list(created.sites.all()) == [site]


@pytest.mark.parametrize(
    ("first", "second"),
    [
        pytest.param("12345678", "12345678", id="qua-yeu"),
        pytest.param(NEW_PASSWORD, "khac", id="nhap-lai-khong-khop"),
        pytest.param("", "", id="trong"),
        pytest.param("nguyenthoxay", "nguyenthoxay", id="giong-ten-dang-nhap"),
    ],
)
def test_bad_initial_password_is_rejected(
    client: Client, admin: User, first: str, second: str
) -> None:
    client.force_login(admin)
    data = form_data(username="nguyenthoxay", password1=first, password2=second)
    assert client.post(f"{USERS}new/", data).status_code == 200
    assert not User.objects.filter(username="nguyenthoxay").exists()


def test_edit_replaces_access_but_keeps_what_it_does_not_manage(
    client: Client, admin: User
) -> None:
    account = grant_role(UserFactory.create(username="thoxay"), "maintenance_leader")
    account.groups.add(Group.objects.create(name="Nhóm riêng"))
    codenames = ("view_loginattempt", "wo_open")
    account.user_permissions.add(*Permission.objects.filter(codename__in=codenames))
    client.force_login(admin)

    form = client.get(f"{USERS}{account.pk}/").context["form"]
    assert form["maintenance_role"].value() == "maintenance_leader"
    assert form["extra_permissions"].value() == ["wo_open"]

    data = form_data(maintenance_role="guest", extra_permissions=["wo_close"])
    assert client.post(f"{USERS}{account.pk}/", data).status_code == 302
    assert set(account.groups.values_list("name", flat=True)) == {"Bảo trì / Khách", "Nhóm riêng"}
    held = set(account.user_permissions.values_list("codename", flat=True))
    assert held == {"view_loginattempt", "wo_close"}


def test_header_shows_signed_in_user_when_editing_someone(
    client: Client, admin: User, user: User
) -> None:
    client.force_login(admin)
    for path in ("", "password/"):
        assert client.get(f"{USERS}{user.pk}/{path}").context["user"] == admin


def test_admin_cannot_lock_themselves_out(client: Client, admin: User) -> None:
    client.force_login(admin)
    data = form_data(username=admin.username)
    del data["is_active"]
    errors = client.post(f"{USERS}{admin.pk}/", data).context["form"].errors
    assert {"is_active", "is_administrator"} <= errors.keys()


def test_reset_password_forces_change_and_ends_sessions(
    client: Client, admin: User, user: User
) -> None:
    other = Client()
    other.force_login(user)
    client.force_login(admin)
    data = {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD}
    assert client.post(f"{USERS}{user.pk}/password/", data).status_code == 302
    user.refresh_from_db()
    assert user.must_change_password
    assert user.check_password(NEW_PASSWORD)
    assert other.get("/")["Location"].startswith("/accounts/login/")


def test_own_password_is_changed_in_account_menu(client: Client, admin: User) -> None:
    client.force_login(admin)
    data = {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD}
    assert client.post(f"{USERS}{admin.pk}/password/", data).status_code == 200
    admin.refresh_from_db()
    assert admin.check_password(PASSWORD)


def test_role_admin_cannot_touch_superuser(client: Client, admin: User) -> None:
    root = UserFactory.create(username="taikhoangoc", is_superuser=True)
    client.force_login(admin)
    assert client.get(f"{USERS}{root.pk}/").status_code == 404
    assert client.post(f"{USERS}{root.pk}/password/", {}).status_code == 404
    assert "taikhoangoc" not in client.get(USERS).content.decode()
    client.force_login(root)
    assert client.get(f"{USERS}{root.pk}/").status_code == 200


def test_unknown_role_or_permission_is_rejected(client: Client, admin: User, user: User) -> None:
    client.force_login(admin)
    data = form_data(maintenance_role="admin", extra_permissions=["view_all_sites"], sites=[999])
    errors = client.post(f"{USERS}{user.pk}/", data).context["form"].errors
    assert {"maintenance_role", "extra_permissions", "sites"} <= errors.keys()


@pytest.mark.usefixtures("roles")
@pytest.mark.parametrize("path", ["", "new/", "{pk}/", "{pk}/password/"])
def test_only_admin_manages_users(client: Client, user: User, path: str) -> None:
    manager = grant_role(UserFactory.create(), "maintenance_manager", "asset_manager")
    client.force_login(manager)
    assert client.get(USERS + path.format(pk=user.pk)).status_code == 403


def test_search_by_full_name_without_accents(client: Client, admin: User) -> None:
    UserFactory.create(username="a1", last_name="Nguyễn Thị", first_name="Quỹ")
    UserFactory.create(username="a2", last_name="Trần", first_name="Quỹ")
    client.force_login(admin)
    page = client.get(USERS, {"q": "nguyen quy"}).content.decode()
    assert "Nguyễn Thị Quỹ" in page
    assert "Trần Quỹ" not in page


def test_missing_role_groups_block_saving(client: Client, user: User) -> None:
    client.force_login(UserFactory.create(is_superuser=True))
    response = client.post(f"{USERS}{user.pk}/", form_data(maintenance_role="guest"))
    assert "sync_roles" in response.content.decode()
    assert not user.groups.exists()
