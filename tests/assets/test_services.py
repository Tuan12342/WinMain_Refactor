from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from django.core.exceptions import ValidationError
from django.db import connection, transaction

from apps.accounts.models import User
from apps.assets.models import Asset, AssetCategory, AssetClass
from apps.assets.services import create_asset, create_category, delete_category, rename_asset
from tests.factories import UserFactory, make_asset, make_site


def category(sys_code: int) -> AssetCategory:
    return AssetCategory.objects.get(depth=1, sys_code=sys_code)


@pytest.mark.django_db
@pytest.mark.fr("FR-011")
def test_full_name_is_path() -> None:
    root = make_asset("Xưởng")
    machine = make_asset("Máy nghiền", make_asset("Dây chuyền 1", root))
    assert machine.full_name == "Xưởng / Dây chuyền 1 / Máy nghiền"
    assert str(machine) == machine.full_name


@pytest.mark.django_db
@pytest.mark.fr("FR-011")
def test_rename_updates_descendants(admin: User) -> None:
    root = make_asset("Xưởng Clinker")
    line = make_asset("Xưởng Clinker", root)
    make_asset("Lò", line)
    other = make_asset("Xưởng Clinker 2")
    make_asset("Lò", other)

    stale = Asset.objects.get(pk=root.pk)
    rename_asset(stale, "  Xưởng Nung  ", by=admin)

    assert stale.name == "Xưởng Nung"
    assert stale.updated_by == admin
    names = list(Asset.objects.values_list("full_name", flat=True))
    assert names == [
        "Xưởng Nung",
        "Xưởng Nung / Xưởng Clinker",
        "Xưởng Nung / Xưởng Clinker / Lò",
        "Xưởng Clinker 2",
        "Xưởng Clinker 2 / Lò",
    ]


@pytest.mark.django_db
@pytest.mark.fr("FR-011")
def test_rename_middle_node_keeps_ancestors(admin: User) -> None:
    root = make_asset("Xưởng / A")
    line = make_asset("Dây chuyền", root)
    child = make_asset("Máy", line)
    rename_asset(line, "DC", by=admin)
    child.refresh_from_db()
    assert child.full_name == "Xưởng / A / DC / Máy"


@pytest.mark.django_db
def test_rename_rejects_empty_and_out_of_scope(user: User, admin: User) -> None:
    root = make_asset("Xưởng A")
    with pytest.raises(ValidationError):
        rename_asset(root, "  ", by=admin)
    with pytest.raises(ValidationError):
        rename_asset(root, "Tên khác", by=user)


@pytest.mark.django_db
@pytest.mark.fr("FR-010")
def test_asset_class_comes_from_category_root(admin: User) -> None:
    pumps = create_category(parent=category(AssetClass.EQUIPMENT), name="Bơm", by=admin)
    slurry = create_category(parent=pumps, name="Bơm bùn", by=admin)
    assert make_asset("Bơm 1", category=slurry).asset_class == AssetClass.EQUIPMENT
    assert make_asset("Kho", category=category(1)).asset_class == AssetClass.LOCATION
    assert make_asset("Cờ lê", category=category(3)).asset_class == AssetClass.TOOL


@pytest.mark.django_db
def test_create_respects_site(user: User) -> None:
    own, foreign = make_asset("Xưởng A"), make_asset("Xưởng B")
    make_site("A", own, user)
    pump = category(2)
    assert create_asset(parent=own, by=user, name="Máy", category=pump).created_by == user
    for parent in (foreign, None):
        with pytest.raises(ValidationError):
            create_asset(parent=parent, by=user, name="Máy", category=pump)


@pytest.mark.django_db
def test_category_with_children_or_root_cannot_be_deleted(admin: User) -> None:
    root = category(2)
    parent = create_category(parent=root, name="Bơm", by=admin)
    child = create_category(parent=parent, name="Bơm bùn", by=admin)
    for blocked in (root, parent):
        with pytest.raises(ValidationError):
            delete_category(blocked)
    delete_category(child)
    delete_category(parent)
    assert AssetCategory.objects.count() == 3
    assert not any(AssetCategory.objects.find_problems())


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_tree_writes() -> None:
    """Nhiều kết nối cùng thêm con và đổi tên cha, dùng đối tượng cha đã cũ."""
    owner = UserFactory.create(is_superuser=True)
    root = make_asset("Xưởng", by=owner)
    line = make_asset("Dây chuyền", root, by=owner)

    def write(number: int) -> None:
        try:
            if number % 4 == 0:
                rename_asset(line, f"Dây chuyền {number}", by=owner)
            else:
                parent = line if number % 2 else root
                child = make_asset(f"Máy {number}", parent, by=owner)
                make_asset("Cụm", child, by=owner)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(write, range(24)))

    assert not any(Asset.objects.find_problems())
    assert Asset.objects.count() == 2 + 18 * 2
    for asset in Asset.objects.filter(depth__gt=1):
        assert asset.full_name == f"{Asset.objects.get_parent(asset).full_name} / {asset.name}"


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_tree_lock_is_held_until_commit() -> None:
    """Kết nối thứ hai không lấy được khoá cây khi transaction đầu chưa xong."""

    def try_lock() -> bool:
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(
                    "SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0))", ["asset-tree"]
                )
                return bool(cursor.fetchone()[0])
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=1) as pool:
        with transaction.atomic():
            make_asset("Xưởng")
            assert not pool.submit(try_lock).result(timeout=10)
        assert pool.submit(try_lock).result(timeout=10)


@pytest.mark.django_db
def test_create_rejects_blank_name() -> None:
    with pytest.raises(ValidationError):
        make_asset("   ")
