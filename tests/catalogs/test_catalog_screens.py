from __future__ import annotations

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.test import Client

from apps.accounts.models import Department, Employee, Job, User
from apps.assets.models import AssetCategory, AssetStatus
from apps.catalogs.models import ErrorType, Part, Task, TaskGroup, Uom
from apps.core.crud.definition import all_definitions
from tests.factories import UserFactory, grant_role, make_asset

pytestmark = pytest.mark.django_db
ALL = {definition.slug: definition for definition in all_definitions()}
EDITABLE = [slug for slug, definition in ALL.items() if definition.fields]


@pytest.mark.parametrize("slug", ALL)
def test_list_and_create_pages_open(client: Client, slug: str) -> None:
    client.force_login(UserFactory.create(is_superuser=True))
    assert client.get(f"/catalogs/{slug}/").status_code == 200
    assert client.get(f"/catalogs/{slug}/", {"q": "không có\0"}).status_code == 200
    expected = 200 if slug in EDITABLE else 403
    assert client.get(f"/catalogs/{slug}/new/").status_code == expected


def test_create_edit_delete(client: Client, admin: User) -> None:
    client.force_login(admin)
    url = "/catalogs/error-types/"
    client.post(f"{url}new/", {"code": "CO", "name": "Phần cơ khí", "active": "on"})
    item = ErrorType.objects.get()
    assert (item.name, item.created_by, item.updated_by) == ("Phần cơ khí", admin, admin)

    client.post(f"{url}{item.pk}/", {"code": "CO", "name": "Cơ khí"})
    item.refresh_from_db()
    assert (item.name, item.active) == ("Cơ khí", False)

    assert "Không khôi phục được" in client.get(f"{url}{item.pk}/delete/").content.decode()
    assert ErrorType.objects.exists()
    assert client.post(f"{url}{item.pk}/delete/").status_code == 302
    assert not ErrorType.objects.exists()


def test_item_in_use_is_not_deleted(client: Client, admin: User) -> None:
    status = AssetStatus.objects.get(name="Đang sử dụng")
    make_asset("Máy", status=status)
    client.force_login(admin)
    response = client.post(f"/catalogs/asset-statuses/{status.pk}/delete/")
    assert response.status_code == 409
    assert "không xoá được" in response.content.decode()
    assert AssetStatus.objects.filter(pk=status.pk).exists()


def test_search_ignores_accents(client: Client, admin: User) -> None:
    ErrorType.objects.create(name="Bôi trơn")
    ErrorType.objects.create(name="Phần điện")
    client.force_login(admin)
    page = client.get("/catalogs/error-types/", {"q": "boi tron"}).content.decode()
    assert "Bôi trơn" in page
    assert "Phần điện" not in page


def test_pagination_keeps_query(client: Client, admin: User) -> None:
    Uom.objects.bulk_create(Uom(name=f"Đơn vị {number:03}") for number in range(60))
    client.force_login(admin)
    page = client.get("/catalogs/uoms/", {"q": "đơn vị"}).content.decode()
    assert "1–50 trong 60" in page
    assert "page=2" in page
    second = client.get("/catalogs/uoms/", {"q": "đơn vị", "page": "2"}).content.decode()
    assert "51–60 trong 60" in second


@pytest.mark.parametrize("path", ["new/", "1/", "1/delete/"])
def test_fixed_catalog_is_read_only(client: Client, path: str) -> None:
    client.force_login(UserFactory.create(is_superuser=True))
    response = client.post(f"/catalogs/work-order-statuses/{path}", {"name": "x"})
    assert response.status_code == 403


def test_unknown_catalog_or_item_is_404(client: Client, admin: User) -> None:
    client.force_login(admin)
    assert client.get("/catalogs/khong-co/").status_code == 404
    assert client.get("/catalogs/jobs/999/").status_code == 404


@pytest.mark.usefixtures("roles")
def test_viewer_cannot_open_catalog(client: Client) -> None:
    job = Job.objects.create(name="Thợ hàn")
    client.force_login(grant_role(UserFactory.create(), "guest"))
    assert client.get("/catalogs/jobs/").status_code == 403
    for path in ("new/", f"{job.pk}/", f"{job.pk}/delete/"):
        assert client.post(f"/catalogs/jobs/{path}", {"name": "x"}).status_code == 403


def test_index_and_menu_follow_permissions(client: Client, user: User, admin: User) -> None:
    client.force_login(user)
    assert client.get("/catalogs/").status_code == 403
    assert "Cấu hình" not in client.get("/").content.decode()

    client.force_login(admin)
    page = client.get("/catalogs/employees/").content.decode()
    assert "Cấu hình" in page
    menu = page.partition('aria-label="Menu chính"')[2].partition("</nav>")[0]
    assert menu.count('aria-current="page"') == 1
    # Quản trị không có vai trò bảo trì nên không xem được hướng dẫn công việc.
    assert "/catalogs/tasks/" not in client.get("/catalogs/").content.decode()


def test_task_create_permission_opens_task_screens(client: Client, user: User) -> None:
    user.user_permissions.add(Permission.objects.get(codename="task_create"))
    client.force_login(user)
    data = {"name": "Bơm mỡ", "estimate_hours": "1.5"}
    # Lưu xong về danh sách: người này phải mở được.
    assert client.post("/catalogs/tasks/new/", data, follow=True).status_code == 200
    task = Task.objects.get()
    client.post(f"/catalogs/tasks/{task.pk}/", data | {"name": "Bơm mỡ ổ trục"})
    task.refresh_from_db()
    assert task.name == "Bơm mỡ ổ trục"
    client.post("/catalogs/task-groups/new/", {"name": "Tuần", "tasks": [task.pk]})
    group = TaskGroup.objects.get()
    assert list(group.tasks.all()) == [task]
    assert client.post(f"/catalogs/task-groups/{group.pk}/delete/", follow=True).status_code == 200
    assert not TaskGroup.objects.exists()


def test_negative_price_is_rejected(client: Client, admin: User) -> None:
    client.force_login(admin)
    response = client.post("/catalogs/parts/new/", {"name": "Vòng bi", "price": "-1"})
    assert "price" in response.context["form"].errors
    assert not Part.objects.exists()


@pytest.mark.fr("FR-010")
def test_category_parent_is_chosen_once(client: Client, admin: User) -> None:
    client.force_login(admin)
    url = "/catalogs/asset-categories/"
    assert "parent" in client.post(f"{url}new/", {"name": "Bơm"}).context["form"].errors

    equipment = AssetCategory.objects.get(sys_code=2)
    tools = AssetCategory.objects.get(sys_code=3)
    client.post(f"{url}new/", {"name": "Bơm", "parent": equipment.pk})
    pump = AssetCategory.objects.get(name="Bơm")
    assert (AssetCategory.objects.get_parent(pump), pump.sys_code) == (equipment, 2)

    client.post(f"{url}{pump.pk}/", {"name": "Máy bơm", "parent": tools.pk})
    pump = AssetCategory.objects.get(pk=pump.pk)
    assert (pump.name, AssetCategory.objects.get_parent(pump)) == ("Máy bơm", equipment)
    assert client.post(f"{url}{equipment.pk}/delete/").status_code == 409


def test_department_cannot_be_under_itself(client: Client, admin: User) -> None:
    top = Department.objects.create(name="Nhà máy")
    middle = Department.objects.create(name="Phòng", parent=top)
    bottom = Department.objects.create(name="Tổ", parent=middle)
    client.force_login(admin)
    for parent in (top, bottom):
        data = {"name": "Nhà máy", "parent": parent.pk}
        response = client.post(f"/catalogs/departments/{top.pk}/", data)
        assert "parent" in response.context["form"].errors


def test_employee_account_is_not_shared(client: Client, admin: User, user: User) -> None:
    Employee.objects.create(name="Người cũ", user=user)
    client.force_login(admin)
    data = {"name": "Người mới", "user": user.pk, "active": "on"}
    response = client.post("/catalogs/employees/new/", data)
    assert "user" in response.context["form"].errors


def test_category_in_use_is_not_deleted_and_tree_stays_intact(client: Client, admin: User) -> None:
    client.force_login(admin)
    root = AssetCategory.objects.get(sys_code=2)
    client.post("/catalogs/asset-categories/new/", {"name": "Bơm", "parent": root.pk})
    pump = AssetCategory.objects.get(name="Bơm")
    make_asset("Máy", category=pump)
    assert client.post(f"/catalogs/asset-categories/{pump.pk}/delete/").status_code == 409
    assert AssetCategory.objects.get(pk=root.pk).numchild == 1
    assert not any(AssetCategory.objects.find_problems())


def test_category_root_cannot_be_renamed(client: Client, admin: User) -> None:
    root = AssetCategory.objects.get(sys_code=2)
    client.force_login(admin)
    response = client.post(f"/catalogs/asset-categories/{root.pk}/", {"name": "Khác"})
    assert "không sửa được" in response.content.decode()
    root.refresh_from_db()
    assert root.name == "Thiết bị"


def test_error_while_saving_is_shown_on_form(
    client: Client, admin: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    def vanished(**kwargs: object) -> None:
        raise ValidationError("Danh mục này vừa bị xoá ở phiên khác.")

    monkeypatch.setattr("apps.assets.forms.create_category", vanished)
    client.force_login(admin)
    root = AssetCategory.objects.get(sys_code=2)
    data = {"name": "Bơm", "parent": root.pk}
    response = client.post("/catalogs/asset-categories/new/", data)
    assert "vừa bị xoá" in response.content.decode()


def test_zero_is_shown_as_zero(client: Client, admin: User) -> None:
    Part.objects.create(name="Vòng bi", price=0)
    client.force_login(admin)
    rows = client.get("/catalogs/parts/").context["rows"]
    zero = next(cell for cell in rows[0].cells if cell.value == 0 and cell.kind == "text")
    assert render_to_string("core/crud/cell.html", {"cell": zero}).strip().startswith("0")
