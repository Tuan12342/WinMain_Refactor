"""Mục Cấu hình chỉ dành cho quản trị; người khác vẫn có lối vào phần mình sửa được."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission
from django.test import Client

from apps.accounts.models import Employee, User
from apps.accounts.roles import ASSET_ROLES, MAINTENANCE_ROLES
from tests.factories import UserFactory, grant_role

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.fr("FR-074"),
    pytest.mark.usefixtures("roles"),
]
NON_ADMIN = [role.key for role in (*MAINTENANCE_ROLES, *ASSET_ROLES)]
CLOSED = (
    "/catalogs/",
    "/catalogs/employees/",
    "/catalogs/parts/",
    "/catalogs/work-order-statuses/",
    "/assets/sites/",
)


def menu(client: Client, user: User) -> dict[str, list[str]]:
    client.force_login(user)
    sections = client.get("/").context["nav_sections"]
    return {section["label"]: [item["label"] for item in section["items"]] for section in sections}


def task_writer(*roles: str) -> User:
    user = UserFactory.create()
    user.user_permissions.add(Permission.objects.get(codename="task_create"))
    return grant_role(user, *roles)


@pytest.mark.parametrize("role", NON_ADMIN)
def test_config_is_closed_to_non_admin(client: Client, role: str) -> None:
    config = menu(client, task_writer(role)).get("Cấu hình", [])
    assert config == (["Cấu hình chung"] if role == "maintenance_manager" else [])
    for url in CLOSED:
        assert client.get(url).status_code == 403, url


def test_admin_sees_whole_config_section(client: Client) -> None:
    sections = menu(client, grant_role(UserFactory.create(), "admin"))
    assert sections["Cấu hình"] == [
        "Người dùng",
        "Nhân viên",
        "Site",
        "Danh mục",
        "Nhật ký xuất file",
        "Trạng thái hệ thống",
    ]
    for url in CLOSED:
        assert client.get(url).status_code == 200, url
    assert "Về Danh mục" in client.get("/catalogs/parts/").content.decode()


@pytest.mark.parametrize("role", ["guest", "asset_guest", "admin"])
def test_task_writer_enters_from_maintenance_menu(client: Client, role: str) -> None:
    items = menu(client, task_writer(role))["Bảo trì"]
    assert {"Hướng dẫn công việc", "Nhóm công việc"} <= set(items)
    for slug in ("tasks", "task-groups"):
        page = client.get(f"/catalogs/{slug}/")
        assert page.status_code == 200
        # Trang Danh mục đóng với ai thì người đó không được thấy nút dẫn tới.
        assert ("Về Danh mục" in page.content.decode()) is (role == "admin")


def test_fixed_catalog_has_no_edit_controls_for_admin(client: Client) -> None:
    client.force_login(grant_role(UserFactory.create(), "admin"))
    context = client.get("/catalogs/work-order-statuses/").context
    assert "create_url" not in context
    assert "import_url" not in context
    assert context["rows"]
    assert all(row.url is None for row in context["rows"])


def test_viewer_has_no_task_entry(client: Client) -> None:
    items = menu(client, grant_role(UserFactory.create(), "guest"))["Bảo trì"]
    assert not {"Hướng dẫn công việc", "Nhóm công việc"} & set(items)
    assert client.get("/catalogs/tasks/").status_code == 403


@pytest.mark.parametrize(
    ("role", "expected"),
    [("asset_guest", False), ("asset_staff", True), ("maintenance_manager", True)],
)
def test_asset_categories_enter_from_asset_menu(client: Client, role: str, expected: bool) -> None:
    items = menu(client, grant_role(UserFactory.create(), role))["Tài sản"]
    assert ("Danh mục tài sản" in items) is expected
    status = client.get("/catalogs/asset-categories/").status_code
    assert status == (200 if expected else 403)


@pytest.mark.parametrize("lookup", ["employees", "active-employees"])
def test_form_pickers_still_work_for_guest(client: Client, lookup: str) -> None:
    Employee.objects.create(name="Đỗ Thị Hoà")
    client.force_login(grant_role(UserFactory.create(), "guest"))
    items = client.get(f"/lookup/{lookup}/?q=do thi hoa").json()["items"]
    assert [item["text"] for item in items] == ["Đỗ Thị Hoà"]
