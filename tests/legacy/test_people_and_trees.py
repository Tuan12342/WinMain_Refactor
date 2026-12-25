"""Người dùng, nhân viên, Site, danh mục: các chỗ trùng hoặc thiếu; nạp lại sau khi dòng đổi."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.contrib.auth.models import Group

from apps.accounts.models import Employee, User
from apps.assets.models import Asset, AssetCategory, Project, Site
from apps.catalogs.models import TaskGroup
from apps.workorders.models import WorkOrder
from tests.factories import PASSWORD

from . import exports
from .exports import ref
from .test_dirty_data import kinds
from .test_import import load, reconcile

pytestmark = pytest.mark.django_db


def run(tmp_path: Path, rows: exports.Rows) -> set[str]:
    folder = exports.write(tmp_path / "e", rows)
    load(folder)
    reconcile(folder)
    return kinds(folder)


def test_one_account_on_two_employees(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["hr.employee"][1]["user_id"] = ref(40)
    assert "Tài khoản gắn nhiều nhân viên" in run(tmp_path, rows)
    assert Employee.objects.get(legacy_id=50).user is not None
    assert Employee.objects.get(legacy_id=51).user is None


def test_native_user_is_adopted_by_username(tmp_path: Path) -> None:
    native = User.objects.create_user("an.tv", password=PASSWORD, must_change_password=False)
    other = Group.objects.create(name="Nhóm riêng")
    native.groups.add(other)
    rows = exports.basic()
    rows["res.users"][0]["active"] = False
    assert "Trùng tên đăng nhập" in run(tmp_path, rows)
    user = User.objects.get(username="an.tv")
    assert (user.pk, user.legacy_id) == (native.pk, 40)
    assert user.check_password(PASSWORD)
    assert not user.must_change_password
    assert other in user.groups.all()
    assert not user.is_active


def test_old_login_cannot_take_over_the_admin_account(tmp_path: Path) -> None:
    User.objects.create_superuser("an.tv", password=PASSWORD)
    with pytest.raises(ValueError, match="trùng tên"):
        load(exports.write(tmp_path / "e", exports.basic()))
    assert User.objects.get(username="an.tv").legacy_id is None


def test_native_employee_keeps_its_account(tmp_path: Path) -> None:
    native = Employee.objects.create(name="x", user=User.objects.create_user("an.tv"))
    assert "Tài khoản gắn nhiều nhân viên" in run(tmp_path, exports.basic())
    native.refresh_from_db()
    assert native.user is not None


def test_second_import_can_swap_unique_values(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["cmms.sites"].append(exports.row("cmms.sites", 7, name="Bà Rịa"))
    run(tmp_path, rows)
    rows["hr.employee"][0]["user_id"], rows["hr.employee"][1]["user_id"] = False, ref(40)
    rows["cmms.sites"][1]["name"], rows["cmms.sites"][2]["name"] = "Bà Rịa", "Phú Mỹ"
    first, second = rows["cmms.work.order"]
    first["code"], second["code"] = second["code"], first["code"]
    rows["mail.followers"] = []
    run(tmp_path, rows)
    assert Site.objects.get(legacy_id=5).name == "Bà Rịa"


def test_sites_with_one_name(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["cmms.sites"] += [
        exports.row("cmms.sites", 7, name="Phú Mỹ"),
        exports.row("cmms.sites", 8, name="Phú Mỹ"),
    ]
    assert "Tên Site trùng" in run(tmp_path, rows)
    names = list(Site.objects.filter(legacy_id__in=[5, 7, 8]).order_by("legacy_id"))
    assert [site.name for site in names] == ["Phú Mỹ", "Phú Mỹ (2)", "Phú Mỹ (3)"]
    # Không biết dự án thuộc Site nào trong ba Site.
    assert Project.objects.get(legacy_id=6).site.is_system


def test_category_with_unreadable_parent(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["cmms.asset.category"] += [
        exports.row("cmms.asset.category", 61, name="Lạc", parent_id=ref(999), sys_code=2),
        exports.row("cmms.asset.category", 62, name="Con của lạc", parent_id=ref(61)),
    ]
    assert "Liên kết không đọc được" in run(tmp_path, rows)
    lost = AssetCategory.objects.get(legacy_id=61)
    parent = AssetCategory.objects.get_parent(lost)
    assert parent is not None and parent.is_root()
    assert AssetCategory.objects.get_parent(AssetCategory.objects.get(legacy_id=62)) == lost
    assert AssetCategory.objects.find_problems() == ([], [], [], [], [])


def test_second_import_follows_changed_rows(tmp_path: Path) -> None:
    rows = exports.basic()
    run(tmp_path, rows)
    rows["res.users"][0] |= {"groups_id": [], "active": False}
    rows["cmms.task.group"][0]["task_ids"] = []
    rows["cmms.asset"][1]["parent_id"] = False
    rows["cmms.asset"][0]["parent_id"] = ref(101)
    category = rows["cmms.asset.category"][3]
    category |= {"name": "Bơm mới", "parent_id": ref(1), "sys_code": 1}
    rows["cmms.work.order"][0]["work_order_status"] = ref(7)
    run(tmp_path, rows)
    user = User.objects.get(username="an.tv")
    assert not user.is_active and not user.groups.exists()
    assert not TaskGroup.objects.get(legacy_id=86).tasks.exists()
    assert Asset.objects.get(legacy_id=100).full_name == "Bơm 1 / Nhà máy"
    assert Asset.objects.find_problems() == ([], [], [], [], [])
    moved = AssetCategory.objects.get(legacy_id=60)
    assert moved.name == "Bơm mới"
    assert AssetCategory.objects.get_parent(moved).legacy_id == 1
    assert WorkOrder.objects.get(legacy_id=200).status.legacy_id == 7
