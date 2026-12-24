from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.assets.asset_forms import AssetForm
from apps.assets.boms import add_parts_from_boms
from apps.assets.models import Asset, AssetClass, AssetStatus
from apps.assets.services import create_category, delete_asset, update_asset
from apps.catalogs.models import Bom, BomLine, Part, Uom
from apps.core.models import ChangeLog, Comment
from tests.factories import make_asset, make_site, make_work_order

from .test_services import category

pytestmark = pytest.mark.django_db


@pytest.mark.fr("FR-012")
def test_update_keeps_tree_columns_changed_elsewhere(admin: User) -> None:
    root = make_asset("Xưởng")
    machine = make_asset("Máy", root)
    stale = Asset.objects.get(pk=machine.pk)
    make_asset("Cụm", machine)
    updated = update_asset(
        stale,
        by=admin,
        name="Máy nghiền",
        serial="S1",
        depreciation_years=Decimal(2),
        in_service_date=date(2021, 6, 23),
    )
    assert (updated.numchild, updated.full_name) == (1, "Xưởng / Máy nghiền")
    assert Asset.objects.get(name="Cụm").full_name == "Xưởng / Máy nghiền / Cụm"
    assert not any(Asset.objects.find_problems())
    log = {entry.field: entry.new_value for entry in ChangeLog.objects.all()}
    assert log == {
        "name": "Máy nghiền",
        "serial": "S1",
        "depreciation_years": "2.00",
        "in_service_date": "23-06-2021",
    }


@pytest.mark.fr("FR-010")
def test_class_follows_new_category(admin: User) -> None:
    machine = make_asset("Máy")
    tools = create_category(parent=category(3), name="Cờ lê", by=admin)
    assert update_asset(machine, by=admin, category=tools).asset_class == AssetClass.TOOL


@pytest.mark.fr("FR-014")
def test_parent_field_ignored_on_update(admin: User) -> None:
    root, other = make_asset("Xưởng"), make_asset("Xưởng khác")
    machine = make_asset("Máy", root)
    data = {
        "name": "Máy",
        "category": machine.category_id,
        "placement": "part_of",
        "serial": "S2",
        "parent": other.pk,
        "path": other.path,
    }
    form = AssetForm(data, instance=machine, user=admin)
    assert form.is_valid(), form.errors
    assert "parent" not in form.fields
    form.save()
    machine.refresh_from_db()
    assert (machine.full_name, machine.serial) == ("Xưởng / Máy", "S2")
    with pytest.raises(TypeError):
        update_asset(machine, by=admin, path=other.path)


@pytest.mark.fr("FR-016")
def test_fixed_statuses() -> None:
    assert set(AssetStatus.objects.values_list("name", flat=True)) == {
        "Đang bảo hành",
        "Đang sử dụng",
        "Ngừng sử dụng",
        "Đang hiệu chuẩn/kiểm định",
    }


def test_update_and_delete_respect_site(user: User) -> None:
    make_site("A", make_asset("Xưởng A"), user)
    foreign = make_asset("Xưởng B")
    with pytest.raises(ValidationError):
        update_asset(foreign, by=user, serial="x")
    with pytest.raises(ValidationError):
        delete_asset(foreign, by=user)


def test_delete_is_blocked_when_used(admin: User) -> None:
    root = make_asset("Xưởng")
    machine, related, spare = (make_asset(name, root) for name in ("Máy", "Quạt", "Dư"))
    order = make_work_order(machine)
    order.related_assets.add(related)
    make_site("Một phần", spare)
    for blocked in (root, machine, related, spare):
        with pytest.raises(ValidationError, match="Ngừng sử dụng"):
            delete_asset(blocked, by=admin)
    assert Asset.objects.count() == 4


def test_delete_clears_chatter(admin: User) -> None:
    root = make_asset("Xưởng")
    machine = make_asset("Máy", root)
    Comment.objects.create(target=machine, author=admin, body="Nhập nhầm")
    delete_asset(machine, by=admin)
    assert not Comment.objects.exists()
    root.refresh_from_db()
    assert root.numchild == 0
    assert not any(Asset.objects.find_problems())


@pytest.mark.fr("FR-015")
def test_bom_update_is_repeatable(admin: User) -> None:
    uom = Uom.objects.create(name="Cái")
    bearing, oil, retired = (Part.objects.create(name=n) for n in ("Vòng bi", "Dầu", "Cũ"))
    Part.objects.filter(pk=retired.pk).update(active=False)
    first, second = Bom.objects.create(name="A"), Bom.objects.create(name="B")
    BomLine.objects.create(bom=first, part=bearing, quantity=2, price=100, uom=uom)
    BomLine.objects.create(bom=second, part=bearing, quantity=9)
    BomLine.objects.create(bom=second, part=oil, quantity=5)
    BomLine.objects.create(bom=second, part=retired, quantity=1)
    machine = make_asset("Máy")
    machine.boms.set([first, second])

    assert add_parts_from_boms(machine, by=admin) == 2
    assert dict(machine.parts.values_list("part__name", "quantity")) == {"Vòng bi": 2, "Dầu": 5}
    machine.parts.filter(part=bearing).update(quantity=7)
    assert add_parts_from_boms(machine, by=admin) == 0
    line = machine.parts.get(part=bearing)
    assert (line.quantity, line.price, line.uom) == (7, 100, uom)
