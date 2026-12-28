from __future__ import annotations

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.core.dashboard import MAX_TILES
from apps.core.models import SavedFilter
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, grant_workflow, make_work_order
from tests.workorders.conftest import Plant, plant

__all__ = ["plant"]
pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-073")]


def tile_names(client: Client) -> list[str]:
    return [tile["saved"].name for tile in client.get("/").context["tiles"]]


def tile_named(client: Client, name: str) -> dict[str, object]:
    tiles = client.get("/").context["tiles"]
    return next(tile for tile in tiles if tile["saved"].name == name)


def act(client: Client, name: str, action: str, **extra: str) -> None:
    saved = SavedFilter.objects.get(name=name)
    response = client.post(f"/filters/{saved.pk}/pin/", {"action": action, **extra})
    assert response.status_code == 302


def test_default_tiles(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    make_work_order(plant.machine, "Chờ mở", Status.CHECKED)
    make_work_order(plant.machine, "Chờ đóng", Status.WAITING_CLOSE)
    assert tile_names(client) == ["Việc của tôi", "Quá hạn", "Chờ tôi duyệt"]
    assert tile_named(client, "Việc của tôi")["total"] == 1
    assert tile_named(client, "Quá hạn")["total"] == 1
    assert tile_named(client, "Chờ tôi duyệt")["total"] == 2


def test_tiles_leave_out_the_legacy_backlog(client: Client, plant: Plant) -> None:
    late = plant.orders[0]
    make_work_order(plant.machine, "Chờ đóng", Status.WAITING_CLOSE)
    WorkOrder.objects.filter(status__code__in=[Status.OPEN, Status.WAITING_CLOSE]).update(
        is_backlog=True
    )
    client.force_login(plant.manager)
    for name in ("Việc của tôi", "Quá hạn", "Chờ tôi duyệt"):
        assert tile_named(client, name)["total"] == 0, name
    WorkOrder.objects.filter(pk=late.pk).update(is_backlog=False)
    assert tile_named(client, "Quá hạn")["total"] == 1


def test_approval_tile_follows_permissions(client: Client, plant: Plant) -> None:
    staff = grant_role(UserFactory.create(), "maintenance_staff")
    client.force_login(staff)
    assert tile_names(client) == ["Việc của tôi", "Quá hạn"]
    # Dùng bộ lọc sẵn mà không có quyền duyệt thì không có gì.
    assert client.get("/lists/work-orders/?preset=awaiting_me").context["total"] == 0


def test_defaults_wait_until_a_role_is_given_and_never_return(client: Client, roles: None) -> None:
    user = UserFactory.create()
    client.force_login(user)
    assert "Chưa ghim gì" in client.get("/").content.decode()
    grant_role(user, "guest")
    assert tile_names(client) == ["Việc của tôi", "Quá hạn"]
    act(client, "Quá hạn", "unpin")
    act(client, "Việc của tôi", "unpin")
    assert tile_names(client) == []


def test_pin_order_unpin(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    client.get("/")
    data = {"name": "Tài sản xưởng", "params": "view=list", "pin": "count"}
    client.post("/lists/assets/filters/", data)
    every = ["Việc của tôi", "Quá hạn", "Chờ tôi duyệt", "Tài sản xưởng"]
    assert tile_names(client) == every
    act(client, "Tài sản xưởng", "up")
    act(client, "Tài sản xưởng", "up")
    act(client, "Việc của tôi", "down")
    assert tile_names(client) == ["Tài sản xưởng", "Việc của tôi", "Quá hạn", "Chờ tôi duyệt"]
    # Ô đầu không lên được nữa, ô cuối không xuống được nữa.
    act(client, "Tài sản xưởng", "up")
    act(client, "Chờ tôi duyệt", "down")
    assert tile_names(client) == ["Tài sản xưởng", "Việc của tôi", "Quá hạn", "Chờ tôi duyệt"]
    act(client, "Quá hạn", "unpin")
    assert tile_names(client) == ["Tài sản xưởng", "Việc của tôi", "Chờ tôi duyệt"]
    act(client, "Quá hạn", "pin", **{"from": "list"})
    assert tile_names(client)[-1] == "Quá hạn"
    assert client.get("/?edit=1").status_code == 200


def test_tile_runs_in_viewer_scope(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    client.post("/lists/work-orders/filters/", {"name": "Tất cả", "params": "", "pin": "list"})
    tile = tile_named(client, "Tất cả")
    assert tile["total"] == len(plant.orders)
    assert "Của Site khác" not in client.get("/").content.decode()
    # Mất quyền xem danh sách thì ô biến mất, không lỗi.
    plant.manager.groups.clear()
    assert tile_names(client) == []


def test_display_choices(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    client.get("/")
    act(client, "Quá hạn", "pin", display="chart")
    assert "data-bars" in client.get("/").content.decode()
    assert "js/chart.js" in client.get("/").content.decode()
    act(client, "Quá hạn", "pin", display="count")
    assert tile_named(client, "Quá hạn")["display"] == "count"
    act(client, "Quá hạn", "pin", display="hack")
    assert tile_named(client, "Quá hạn")["display"] == "count"
    # Biểu đồ chỉ là hình; link phải mở được bảng số liệu.
    act(client, "Quá hạn", "pin", display="chart")
    url = str(tile_named(client, "Quá hạn")["figures_url"])
    assert "chart-table" in client.get(url).content.decode()


def test_list_without_bars_cannot_be_a_chart_tile(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    client.post("/lists/meter-readings/filters/", {"name": "Đọc", "params": "", "pin": "list"})
    assert "chart" not in tile_named(client, "Đọc")["displays"]  # type: ignore[operator]
    act(client, "Đọc", "pin", display="chart")
    assert tile_named(client, "Đọc")["display"] == "list"


def test_new_approver_gets_the_approval_tile_once(client: Client, roles: None) -> None:
    user = grant_role(UserFactory.create(), "maintenance_staff")
    client.force_login(user)
    assert tile_names(client) == ["Việc của tôi", "Quá hạn"]
    act(client, "Quá hạn", "unpin")
    grant_workflow(user)
    assert tile_names(client) == ["Việc của tôi", "Chờ tôi duyệt"]
    act(client, "Chờ tôi duyệt", "unpin")
    assert tile_names(client) == ["Việc của tôi"]


def test_pinning_from_a_list_keeps_what_is_shown(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    client.get("/")
    act(client, "Quá hạn", "pin", display="count")
    act(client, "Quá hạn", "unpin")
    saved = SavedFilter.objects.get(name="Quá hạn")
    data = {"action": "pin", "from": "list", "params": "view=list&q=bơm"}
    response = client.post(f"/filters/{saved.pk}/pin/", data)
    assert response["Location"] == "/lists/work-orders/?view=list&q=b%C6%A1m"
    assert tile_named(client, "Quá hạn")["display"] == "count"


def test_hidden_tiles_do_not_use_up_the_limit(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    client.get("/")
    SavedFilter.objects.bulk_create(
        SavedFilter(user=plant.manager, list_key="export-logs", name=f"Ẩn {n}", is_pinned=True)
        for n in range(MAX_TILES)
    )
    client.post("/lists/assets/filters/", {"name": "Máy", "params": "", "pin": "count"})
    assert "Máy" in tile_names(client)


def test_number_of_tiles_is_limited(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    client.get("/")
    for number in range(MAX_TILES):
        data = {"name": f"Ô {number}", "params": "", "pin": "count"}
        response = client.post("/lists/work-orders/filters/", data, follow=True)
    assert f"tối đa {MAX_TILES} ô" in response.content.decode()
    assert len(tile_names(client)) == MAX_TILES
    assert SavedFilter.objects.filter(name=f"Ô {MAX_TILES - 1}", is_pinned=False).exists()


def test_other_people_cannot_change_my_tiles(client: Client, plant: Plant, admin: User) -> None:
    client.force_login(plant.manager)
    client.get("/")
    saved = SavedFilter.objects.get(name="Quá hạn")
    client.force_login(admin)
    assert client.post(f"/filters/{saved.pk}/pin/", {"action": "unpin"}).status_code == 404
