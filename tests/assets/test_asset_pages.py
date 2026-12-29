from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import Employee, User
from apps.assets.models import Asset, AssetEvent, LocationHistory
from apps.catalogs.models import Bom, BomLine, EventType, Part, Partner
from apps.core.models import ChangeLog
from apps.workorders.models import WorkOrderPart
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, make_asset, make_site, make_work_order
from tests.scoping import assert_url_isolated

from .conftest import Yard

pytestmark = pytest.mark.django_db
TABS = ("parts", "events", "employees", "documents", "history")


def form_data(asset: Asset, **changes: Any) -> dict[str, Any]:
    asset.refresh_from_db()
    return {
        "name": asset.name,
        "code": asset.code,
        "serial": asset.serial,
        "category": asset.category_id,
        "placement": asset.placement,
        "version": asset.updated_at.isoformat(),
    } | changes


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize(
    "path", ["", "relocate/", "delete/", *(f"tabs/{tab}/" for tab in TABS), "lines/partners/"]
)
def test_pages_are_isolated(client: Client, yard: Yard, admin: User, path: str) -> None:
    user = grant_role(yard.staff, "asset_manager")
    if path.startswith("tabs/"):
        # Tab chỉ đọc nên POST bị chặn trước khi tìm tài sản.
        client.force_login(user)
        assert client.get(yard.url(path)).status_code == 200
        assert client.get(yard.foreign_url(path)).status_code == 404
        return
    assert_url_isolated(client, user, yard.url(path), yard.foreign_url(path))


@pytest.mark.fr("FR-001")
def test_partial_posts_are_isolated(client: Client, yard: Yard) -> None:
    for path in ("boms/", "employees/", "lines/parts/", "lines/parts/1/", "images/1/"):
        assert client.post(yard.foreign_url(path), {}).status_code == 404, path
    assert client.get(f"/assets/tree/{yard.foreign.pk}/").status_code == 404


@pytest.mark.fr("FR-012")
def test_save_and_stale_version(client: Client, yard: Yard) -> None:
    old = form_data(yard.machine, serial="S-CŨ")
    data = form_data(yard.machine, serial="S-10", warranty_start="2026-01-01")
    response = client.post(yard.url(), data | {"tab": "info"})
    assert response.status_code == 302
    assert response["Location"].endswith("?tab=info")
    yard.machine.refresh_from_db()
    assert (yard.machine.serial, yard.machine.code) == ("S-10", "M1")

    page = client.post(yard.url(), old).content.decode()
    assert "vừa được người khác sửa" in page
    assert "Serial" in page
    assert 'value="S-CŨ"' in page
    yard.machine.refresh_from_db()
    assert yard.machine.serial == "S-10"


@pytest.mark.fr("FR-015")
def test_error_opens_its_tab(client: Client, yard: Yard) -> None:
    data = form_data(yard.machine, warranty_start="2026-02-01", warranty_end="2026-01-01")
    context = client.post(yard.url(), data).context
    assert context["active_tab"] == "warranty"
    assert "warranty_end" in context["form"].errors


def test_viewer_sees_text_not_inputs(client: Client, yard: Yard) -> None:
    viewer = grant_role(UserFactory.create(), "asset_guest")
    yard.site.users.add(viewer)
    client.force_login(viewer)
    page = client.get(yard.url()).content.decode()
    assert "SR-9" in page
    assert 'name="serial"' not in page
    assert "Đổi vị trí" not in page
    assert client.post(yard.url(), form_data(yard.machine)).status_code == 403
    for path in ("relocate/", "delete/"):
        assert client.get(yard.url(path)).status_code == 403
    for path in ("boms/", "employees/", "lines/parts/", "lines/events/"):
        assert client.post(yard.url(path), {}).status_code == 403, path
    # Khách của phần tài sản không có quyền xem phiếu, nên lịch sử chỉ có đổi vị trí.
    history = client.get(yard.url("tabs/history/")).content.decode()
    assert "Thay đổi vị trí" in history
    assert "Tổng chi phí" not in history


@pytest.mark.fr("FR-014")
def test_create_under_parent_then_relocate(client: Client, yard: Yard) -> None:
    page = client.get(f"/assets/new/?parent={yard.machine.pk}")
    assert page.context["form"].initial["parent"] == yard.machine
    assert client.get(f"/assets/new/?parent={yard.foreign.pk}").context["form"].initial == {}
    data = {
        "name": "Cụm lăn",
        "category": yard.machine.category_id,
        "placement": "part_of",
        "parent": yard.machine.pk,
    }
    assert (
        "parent"
        in client.post("/assets/new/", data | {"parent": yard.foreign.pk}).context["form"].errors
    )
    assert client.post("/assets/new/", data).status_code == 302
    part = Asset.objects.get(name="Cụm lăn")
    assert part.full_name == "Xưởng A / Máy nghiền / Cụm lăn"

    dialog = client.get(yard.url("relocate/")).content.decode()
    assert "2 tài sản" in dialog
    assert "Site khác" in dialog
    line = make_asset("Dây chuyền", yard.root)
    move = {"moved_at": "2026-12-01T08:00", "target": yard.foreign.pk}
    refused = client.post(yard.url("relocate/"), move)
    assert "target" in refused.context["form"].errors
    refused = client.post(yard.url("relocate/"), move | {"target": part.pk})
    assert "bên trong" in refused.content.decode()
    done = client.post(yard.url("relocate/"), move | {"target": line.pk})
    assert done["HX-Redirect"] == yard.url("?tab=history")
    assert LocationHistory.objects.get().asset_count == 2
    assert "Xưởng A / Dây chuyền" in client.get(yard.url("tabs/history/")).content.decode()


@pytest.mark.fr("FR-015")
def test_lines_boms_and_employees(client: Client, yard: Yard) -> None:
    bearing = Part.objects.create(name="Vòng bi 6205")
    bom = Bom.objects.create(name="Máy nghiền bi")
    BomLine.objects.create(bom=bom, part=bearing, quantity=2)
    page = client.post(yard.url("boms/"), {"boms": [bom.pk]}).content.decode()
    assert "Đã thêm 1 vật tư" in page
    assert (
        "Không có vật tư nào mới"
        in client.post(yard.url("boms/"), {"boms": [bom.pk]}).content.decode()
    )

    line = {"part": bearing.pk, "quantity": 3, "price": 10, "installed_on": "2026-12-01"}
    page = client.post(yard.url("lines/parts/"), line).content.decode()
    assert "01-12-2026" in page
    assert "Cập nhật vật tư từ BOM" in page
    partner = Partner.objects.create(name="SKF Việt Nam")
    client.post(yard.url("lines/partners/"), {"partner": partner.pk, "role": "supplier"})
    assert yard.machine.partners.get().role_label == "Nhà cung cấp"

    worker = Employee.objects.create(name="Trần Thợ", work_phone="0912")
    page = client.post(yard.url("employees/"), {"employees": [worker.pk]}).content.decode()
    assert "0912" in page
    logged = set(ChangeLog.objects.values_list("field", flat=True))
    assert {"boms", "parts", "partners", "employees"} <= logged


@pytest.mark.fr("FR-015")
def test_events_have_their_own_permission(client: Client, yard: Yard) -> None:
    kind = EventType.objects.create(name="Va đập")
    event = {"event_type": kind.pk, "occurred_at": "2026-12-01T08:00"}
    # Nhân viên bảo trì không sửa được tài sản nhưng ghi được sự kiện.
    worker = grant_role(UserFactory.create(), "maintenance_staff")
    yard.site.users.add(worker)
    client.force_login(worker)
    assert client.post(yard.url("lines/parts/"), {}).status_code == 403
    page = client.post(yard.url("lines/events/"), event).content.decode()
    assert "Va đập" in page
    saved = AssetEvent.objects.get()
    assert saved.created_by == worker
    remove = yard.url(f"lines/events/{saved.pk}/")
    assert client.post(remove, {"action": "delete"}).status_code == 403
    manager = grant_role(UserFactory.create(), "maintenance_manager")
    yard.site.users.add(manager)
    client.force_login(manager)
    assert client.post(remove, {"action": "delete"}).status_code == 200
    assert not AssetEvent.objects.exists()


@pytest.mark.fr("FR-015")
def test_history_splits_orders_and_parts(client: Client, yard: Yard) -> None:
    bearing = Part.objects.create(name="Vòng bi")
    for status in (Status.OPEN, Status.DONE, Status.CANCELLED):
        order = make_work_order(yard.machine, status.name, status=status)
        WorkOrderPart.objects.create(work_order=order, part=bearing, actual_quantity=2, price=50)
    make_work_order(yard.foreign, "Phiếu bí mật")
    context = client.get(yard.url("tabs/history/")).context
    counts = {
        key: context[key]["count"]
        for key in ("open_orders", "closed_orders", "planned_parts", "used_parts")
    }
    assert counts == {
        "open_orders": 1,
        "closed_orders": 2,
        "planned_parts": 1,
        "used_parts": 2,
    }
    assert context["total_cost"] == 300


def test_delete_page(client: Client, yard: Yard) -> None:
    client.force_login(grant_role(yard.staff, "asset_manager"))
    blocked = client.post(f"/assets/{yard.root.pk}/delete/")
    assert blocked.status_code == 409
    assert "Ngừng sử dụng" in blocked.content.decode()
    assert client.post(yard.url("delete/")).status_code == 302
    assert not Asset.objects.filter(pk=yard.machine.pk).exists()


@pytest.mark.fr("FR-010")
def test_tree_shows_each_site_root(client: Client, yard: Yard) -> None:
    inner = make_asset("Kho nhỏ", make_asset("Xưởng C"))
    make_site("C", inner, yard.staff)
    nodes = client.get("/assets/tree/").context["nodes"]
    assert [(node.asset.name, node.place) for node in nodes] == [
        ("Xưởng A", ""),
        ("Kho nhỏ", "Xưởng C"),
    ]
    branch = client.get(f"/assets/tree/{yard.root.pk}/").content.decode()
    assert "Máy nghiền" in branch
    found = client.get("/assets/tree/?q=may").content.decode()
    assert "Máy nghiền" in found
    assert "Máy bí mật" not in found


def test_tree_branch_is_paged(client: Client, yard: Yard, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("apps.assets.tree_views.PAGE", 2)
    for number in range(4):
        make_asset(f"Con {number}", yard.machine)
    url = f"/assets/tree/{yard.machine.pk}/"
    first = client.get(url)
    assert [node.asset.name for node in first.context["nodes"]] == ["Con 0", "Con 1"]
    second = client.get(first.context["more_url"])
    assert [node.asset.name for node in second.context["nodes"]] == ["Con 2", "Con 3"]
    assert second.context["more_url"] == ""


@pytest.mark.fr("FR-013")
def test_durations_on_page(client: Client, yard: Yard) -> None:
    yard.machine.in_service_date = timezone.localdate() + timedelta(days=1)
    yard.machine.manufactured_date = timezone.localdate()
    assert (yard.machine.usage_duration, yard.machine.life_duration) == (None, 0)


@pytest.mark.fr("FR-013")
def test_maintenance_date_is_start_plus_service_life(client: Client, yard: Yard) -> None:
    url = f"/assets/{yard.machine.pk}/"
    yard.machine.in_service_date = date(2024, 2, 28)
    yard.machine.save()
    assert yard.machine.maintenance_date is None
    assert "Ngày bảo trì</dt><dd>–</dd>" in client.get(url).content.decode()

    data = page_data(client, url)
    client.post(url, {**data, "service_life_days": "0"})
    yard.machine.refresh_from_db()
    assert yard.machine.service_life_days is None

    client.post(url, {**data, "service_life_days": "366"})
    yard.machine.refresh_from_db()
    assert yard.machine.maintenance_date == date(2025, 2, 28)
    page = client.get(url).content.decode()
    assert "Ngày bắt đầu sử dụng</dt><dd>28-02-2024</dd>" in page
    assert "Ngày bảo trì</dt><dd>28-02-2025</dd>" in page
    assert "28-02-2025" in client.get("/lists/assets/").content.decode()


def page_data(client: Client, url: str) -> dict[str, Any]:
    """Các ô như trình duyệt sẽ gửi từ trang vừa mở, gồm cả giá trị ban đầu."""
    context = client.get(url).context
    stored: dict[str, Any] = json.loads(context["original"])
    return stored | {"version": context["version"], "original": context["original"]}


@pytest.mark.fr("FR-012")
def test_saving_again_keeps_the_other_persons_changes(client: Client, yard: Yard) -> None:
    mine = page_data(client, yard.url()) | {"note": "của tôi", "code": "CUA-TOI"}
    theirs = page_data(client, yard.url()) | {"serial": "MỚI", "code": "CUA-HO"}
    assert client.post(yard.url(), theirs).status_code == 302

    page = client.post(yard.url(), mine)
    body = page.content.decode()
    assert "vừa được người khác sửa" in body
    assert "Mã (đang lưu: “CUA-HO”)" in body
    assert "Serial" not in " ".join(page.context["problems"])
    assert page.context["form"]["serial"].value() == "MỚI"

    again = {name: page.context["form"][name].value() or "" for name in page.context["form"].fields}
    again |= {"version": page.context["version"], "original": page.context["original"]}
    assert client.post(yard.url(), again).status_code == 302
    yard.machine.refresh_from_db()
    saved = (yard.machine.serial, yard.machine.note, yard.machine.code)
    assert saved == ("MỚI", "của tôi", "CUA-TOI")


@pytest.mark.fr("FR-015")
def test_line_actions_return_only_the_lines_block(client: Client, yard: Yard) -> None:
    """Nút trên bảng thay `#lines-parts`; trả thêm gì bên ngoài là trang bị lồng vào nhau."""
    for path in ("tabs/parts/", "lines/parts/?edit=new"):
        body = client.get(yard.url(path)).content.decode().strip()
        assert body.startswith('<section class="lines" id="lines-parts"')
        assert body.endswith("</section>")
        assert body.count("Cập nhật vật tư từ BOM") == 1


@pytest.mark.fr("FR-014")
def test_future_move_is_refused(client: Client, yard: Yard) -> None:
    later = timezone.localtime() + timedelta(days=1)
    data = {"target": yard.root.pk, "moved_at": f"{later:%Y-%m-%dT%H:%M}"}
    assert "moved_at" in client.post(yard.url("relocate/"), data).context["form"].errors
