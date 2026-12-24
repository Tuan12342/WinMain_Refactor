from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone

from apps.accounts.models import Employee, User
from apps.assets.models import Asset, LocationCode, LocationHistory
from apps.assets.record_models import HIDDEN_PLACE
from apps.assets.relocation import relocate
from apps.assets.scoping import visible_assets
from apps.core.models import ChangeLog
from apps.workorders.models import WorkOrder
from tests.factories import UserFactory, make_asset, make_site, make_work_order
from tests.scoping import make_two_sites

pytestmark = pytest.mark.fr("FR-014")


def move(asset: Asset, target: Asset, by: User, **fields: Any) -> LocationHistory:
    options: dict[str, Any] = {
        "location_code": None,
        "moved_at": timezone.now(),
        "responsible": None,
        "reason": "",
    }
    return relocate(asset, target=target, by=by, **(options | fields))


@pytest.mark.django_db
def test_relocate_rejects_descendant_and_out_of_scope(user: User, admin: User) -> None:
    root = make_asset("Xưởng A")
    line = make_asset("Dây chuyền", root)
    machine = make_asset("Máy", line)
    foreign = make_asset("Xưởng B")
    make_site("A", root, user)
    for target in (line, machine):
        with pytest.raises(ValidationError, match="bên trong"):
            move(line, target, admin)
    with pytest.raises(ValidationError, match="ngoài Site"):
        move(line, foreign, user)
    with pytest.raises(ValidationError, match="ngoài Site"):
        move(foreign, line, user)
    with pytest.raises(ValidationError, match="đúng vị trí này"):
        move(machine, line, admin)
    assert not LocationHistory.objects.exists()
    line.refresh_from_db()
    assert line.full_name == "Xưởng A / Dây chuyền"


@pytest.mark.django_db
def test_relocate_moves_subtree_and_scope(admin: User) -> None:
    sites = make_two_sites()
    root_a, root_b = sites.site_a.root, sites.site_b.root
    assert root_a is not None
    assert root_b is not None
    old_code, new_code = (LocationCode.objects.create(code=c, name=c) for c in ("K1", "K2"))
    line = make_asset("Dây chuyền", root_a, location_code=old_code)
    machine = make_asset("Dây chuyền", line)
    order = make_work_order(machine)
    keeper = Employee.objects.create(name="Thủ kho")
    moved_at = timezone.make_aware(datetime(2026, 12, 1, 8))

    # Đối tượng cũ trong bộ nhớ: cây đã đổi sau khi nó được đọc.
    stale = Asset.objects.get(pk=line.pk)
    make_asset("Chen vào", root_a)
    history = move(
        stale,
        root_b,
        admin,
        location_code=new_code,
        moved_at=moved_at,
        responsible=keeper,
        reason=" Sắp lại xưởng ",
    )

    machine.refresh_from_db()
    assert machine.full_name == "Xưởng B / Dây chuyền / Dây chuyền"
    assert stale.location_code == new_code
    assert not any(Asset.objects.find_problems())
    assert (history.from_asset, history.to_asset) == (root_a, root_b)
    assert (history.from_name, history.to_name) == ("Xưởng A", "Xưởng B")
    assert (history.from_code, history.to_code) == (old_code, new_code)
    assert (history.responsible, history.moved_at) == (keeper, moved_at)
    assert (history.reason, history.asset_count) == ("Sắp lại xưởng", 2)

    # Quyền xem đổi theo ngay, cả tài sản lẫn phiếu.
    assert not visible_assets(sites.user_a).filter(pk=machine.pk).exists()
    assert visible_assets(sites.user_b).filter(pk=machine.pk).exists()
    assert not WorkOrder.objects.visible_to(sites.user_a).filter(pk=order.pk).exists()
    assert WorkOrder.objects.visible_to(sites.user_b).filter(pk=order.pk).exists()


@pytest.mark.django_db
@pytest.mark.fr("FR-001")
def test_new_site_does_not_learn_old_place(admin: User) -> None:
    sites = make_two_sites()
    machine = make_asset("Máy", sites.site_a.root)
    assert sites.site_b.root is not None
    move(machine, sites.site_b.root, admin)
    seen = LocationHistory.objects.visible_to(sites.user_b).get()
    assert (seen.source_label, seen.target_label) == (HIDDEN_PLACE, "Xưởng B")
    assert not LocationHistory.objects.visible_to(sites.user_a).exists()
    everything = LocationHistory.objects.visible_to(admin).get()
    assert everything.source_label == "Xưởng A"
    # Chưa đi qua visible_to thì không biết ai đang xem, nên không hiện.
    assert LocationHistory.objects.get().source_label == HIDDEN_PLACE
    log = ChangeLog.objects.filter(object_id=machine.pk)
    assert log.exists()
    assert not any("Xưởng A" in entry.old_value + entry.new_value for entry in log)


@pytest.mark.django_db
def test_only_location_code_changes(admin: User) -> None:
    root = make_asset("Xưởng")
    machine = make_asset("Máy", root)
    code = LocationCode.objects.create(code="K1", name="Kệ 1")
    history = move(machine, root, admin, location_code=code)
    assert history.to_code == code
    machine.refresh_from_db()
    assert (machine.location_code, machine.full_name) == (code, "Xưởng / Máy")


@pytest.mark.django_db
def test_history_survives_deleted_place(admin: User) -> None:
    root, old = make_asset("Xưởng"), make_asset("Kho tạm")
    machine = make_asset("Máy", old)
    move(machine, root, admin)
    old.delete()
    history = LocationHistory.objects.visible_to(admin).get()
    assert history.from_asset is None
    assert history.source_label == "Kho tạm"


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_nested_relocations() -> None:
    """Hai kết nối cùng lúc chuyển hai nhánh lồng nhau, mỗi bên vào trong nhánh của bên kia."""
    owner = UserFactory.create(is_superuser=True)
    root = make_asset("Xưởng", by=owner)
    for round_number in range(5):
        outer = make_asset(f"Ngoài {round_number}", root, by=owner)
        inner = make_asset("Trong", outer, by=owner)
        make_asset("Lõi", inner, by=owner)
        other = make_asset(f"Khác {round_number}", root, by=owner)
        start = Barrier(2)

        def run(
            pair: tuple[Asset, Asset],
            start: Barrier = start,
        ) -> str:
            try:
                start.wait(timeout=10)
                move(pair[0], pair[1], owner)
            except ValidationError as error:
                return " ".join(error.messages)
            finally:
                connection.close()
            return ""

        with ThreadPoolExecutor(max_workers=2) as pool:
            errors = list(pool.map(run, [(inner, other), (other, inner)]))
        # Bên tới sau đọc lại cây, thấy đích đã nằm trong chính nó thì từ chối.
        assert sorted(map(bool, errors)) == [False, True]

    assert not any(Asset.objects.find_problems())
    for asset in Asset.objects.filter(depth__gt=1):
        assert asset.full_name == f"{Asset.objects.get_parent(asset).full_name} / {asset.name}"
