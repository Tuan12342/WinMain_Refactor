"""Hai kết nối chạy chồng nhau, và những request bị sửa tay."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from typing import Any

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from django.test import Client
from django.utils import timezone
from openpyxl import load_workbook

from apps.accounts.models import Employee, User
from apps.assets.models import Asset
from apps.assets.relocation import relocate
from apps.assets.services import lock_asset_tree
from apps.catalogs.models import Part, Uom, WorkOrderStatus
from apps.core.models import Attachment
from apps.repair_requests.models import RepairRequest
from apps.repair_requests.services import (
    back_to_draft,
    cancel,
    create_work_order_from,
    lock_request,
)
from apps.repair_requests.states import State
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import Status
from apps.workorders.transitions import apply
from tests.assets.races import overlap, wait_until_blocked
from tests.factories import UserFactory, grant_role, grant_workflow, make_repair_request

from .conftest import Shop, grant, state_of
from .test_pages import NEW, payload, png, url

pytestmark = pytest.mark.django_db
two_connections = pytest.mark.django_db(transaction=True, serialized_rollback=True)


@pytest.fixture
def boss(shop: Shop) -> User:
    user = grant_workflow(grant_role(UserFactory.create(), "maintenance_manager"))
    shop.site_a.users.add(user)
    return user


def in_own_session(step: Callable[[], None]) -> BaseException | None:
    try:
        with transaction.atomic():
            step()
    except Exception as error:
        return error
    finally:
        connection.close()
    return None


def line_data() -> dict[str, Any]:
    uom = Uom.objects.create(name="Cái")
    part = Part.objects.create(name="Vòng bi", price=5000, uom=uom)
    return {"part": part.pk, "quantity": "2", "price": "5000", "uom": uom.pk}


# ---- Đua giữa hai phiên ----


@pytest.mark.fr("FR-020")
@two_connections
def test_cancel_vs_to_draft_only_one_wins(shop: Shop) -> None:
    """Hai hành động này không khoá cây tài sản: chỉ còn khoá dòng yêu cầu giữ thứ tự."""
    req = make_repair_request(shop.machine)
    first, second = overlap(
        lambda: cancel(req, by=shop.fixer), lambda: back_to_draft(req, by=shop.fixer)
    )
    assert first is None
    assert isinstance(second, ValidationError)
    assert state_of(req) == State.CANCELED


@pytest.mark.fr("FR-023")
@two_connections
@pytest.mark.parametrize("winner", ["create_order", "cancel"])
def test_create_order_vs_cancel(shop: Shop, winner: str) -> None:
    req = make_repair_request(shop.machine)
    moves = {
        "create_order": lambda: create_work_order_from(req, by=shop.fixer),
        "cancel": lambda: cancel(req, by=shop.fixer),
    }
    loser = next(name for name in moves if name != winner)
    first, second = overlap(moves[winner], moves[loser])
    assert first is None
    assert isinstance(second, ValidationError)
    expected = (State.REQUESTED, 1) if winner == "create_order" else (State.CANCELED, 0)
    assert (state_of(req), WorkOrder.objects.count()) == expected


@pytest.mark.fr("FR-023")
@two_connections
def test_part_added_while_order_is_made_is_refused(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(grant(shop.fixer, "wor_enter_parts"))
    line = line_data()
    responses: list[Any] = []
    first, second = overlap(
        lambda: create_work_order_from(req, by=shop.fixer),
        lambda: responses.append(client.post(f"{url(req)}lines/parts/", line)),
    )
    assert (first, second) == (None, None)
    assert "đã khoá" in responses[0].content.decode()
    assert not req.parts.exists()
    assert not WorkOrder.objects.get().parts.exists()


@pytest.mark.fr("FR-023")
@two_connections
def test_part_added_just_before_order_is_copied(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(grant(shop.fixer, "wor_enter_parts"))
    line = line_data()
    first, second = overlap(
        lambda: client.post(f"{url(req)}lines/parts/", line),
        lambda: create_work_order_from(req, by=shop.fixer),
    )
    assert (first, second) == (None, None)
    assert WorkOrder.objects.get().parts.count() == req.parts.count() == 1


@pytest.mark.fr("FR-024")
@two_connections
def test_save_while_order_is_closing(client: Client, shop: Shop, boss: User) -> None:
    """Người đang mở trang bấm lưu đúng lúc phiếu được đóng: không khoá chéo, không ghi đè."""
    req = make_repair_request(shop.machine)
    order = create_work_order_from(req, by=boss)
    WorkOrder.objects.filter(pk=order.pk).update(
        status=WorkOrderStatus.objects.get(code=Status.WAITING_CLOSE),
        actual_start=timezone.now(),
        actual_end=timezone.now(),
    )
    client.force_login(shop.fixer)
    mine = payload(client, req, guidance="Muộn")
    responses: list[Any] = []
    first, second = overlap(
        lambda: apply(order, "close", by=boss),
        lambda: responses.append(client.post(url(req), mine)),
    )
    assert (first, second) == (None, None)
    assert responses[0].status_code == 200
    assert responses[0].context["problems"]
    req.refresh_from_db()
    assert (req.state, req.guidance) == (State.CLOSED, "")


@pytest.mark.fr("FR-022")
@two_connections
def test_edit_waits_for_submit(client: Client, shop: Shop) -> None:
    """Người sau lưu ô chỉ sửa được ở nháp trong lúc yêu cầu đang được gửi."""
    req = make_repair_request(shop.machine, state=State.DRAFT)
    client.force_login(shop.fixer)
    mine = payload(client, req, name="Tên đến muộn")
    sent = payload(client, req, action="submit")
    other = Client()
    other.force_login(shop.sender)
    responses: list[Any] = []
    first, second = overlap(
        lambda: other.post(url(req), sent),
        lambda: responses.append(client.post(url(req), mine)),
    )
    assert (first, second) == (None, None)
    assert "giá trị bạn nhập không dùng được: Tên." in responses[0].content.decode()
    req.refresh_from_db()
    assert (req.state, req.name) == (State.NEW, "Bơm rung mạnh")


# ---- Kanban, chuyển vị trí ----


@pytest.mark.fr("FR-024")
def test_kanban_close_closes_request(client: Client, shop: Shop, boss: User) -> None:
    req = make_repair_request(shop.machine)
    order = create_work_order_from(req, by=boss)
    waiting = WorkOrderStatus.objects.get(code=Status.WAITING_CLOSE)
    WorkOrder.objects.filter(pk=order.pk).update(
        status=waiting, actual_start=timezone.now(), actual_end=timezone.now()
    )
    client.force_login(boss)
    move = {
        "source": waiting.pk,
        "target": WorkOrderStatus.objects.get(code=Status.DONE).pk,
        "confirmed": "1",
    }
    response = client.post(f"/work-orders/{order.pk}/move/", move)
    assert response.status_code == 200, response.content
    assert state_of(req) == State.CLOSED


@pytest.mark.fr("FR-001")
def test_request_and_order_follow_a_moved_asset(
    client: Client, shop: Shop, boss: User, admin: User
) -> None:
    req = make_repair_request(shop.machine)
    order = create_work_order_from(req, by=boss)
    newcomer = grant_role(UserFactory.create(), "maintenance_staff")
    shop.site_b.users.add(newcomer)
    relocate(
        shop.machine,
        target=Asset.objects.get_parent(shop.foreign),
        location_code=None,
        moved_at=timezone.now(),
        responsible=None,
        reason="",
        by=admin,
    )
    pages = (url(req), f"/work-orders/{order.pk}/")
    client.force_login(shop.fixer)
    assert [client.get(page).status_code for page in pages] == [404, 404]
    client.force_login(newcomer)
    assert [client.get(page).status_code for page in pages] == [200, 200]
    assert order.code in client.get(url(req)).content.decode()


# ---- Request sửa tay ----


@pytest.mark.fr("FR-020")
def test_posted_state_and_author_are_ignored(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    forged = {"state": State.CLOSED, "created_by": shop.fixer.pk, "updated_by": shop.fixer.pk}
    client.post(NEW, shop.values(action="save", **forged))
    req = RepairRequest.objects.get()
    client.post(url(req), payload(client, req, **forged))
    req.refresh_from_db()
    assert (req.state, req.created_by, req.updated_by) == (State.DRAFT, shop.sender, shop.sender)


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize("field", ["asset", "detected_by"])
def test_pages_refuse_forged_choices(client: Client, shop: Shop, field: str) -> None:
    """Tài sản của Site khác và nhân viên đã nghỉ."""
    retired = Employee.objects.create(name="Đã nghỉ", active=False)
    bad = shop.foreign.pk if field == "asset" else retired.pk
    client.force_login(shop.sender)
    response = client.post(NEW, shop.values(**{field: bad}))
    assert set(response.context["form"].errors) == {field}
    assert not RepairRequest.objects.exists()
    req = make_repair_request(shop.machine, state=State.DRAFT)
    response = client.post(url(req), payload(client, req, **{field: bad}))
    assert set(response.context["form"].errors) == {field}
    req.refresh_from_db()
    assert getattr(req, f"{field}_id") != bad


def test_add_without_change_leaves_nothing_behind(client: Client, shop: Shop) -> None:
    """Gửi không được thì cũng không để lại bản nháp hay file."""
    user = grant(UserFactory.create(), "add_repairrequest", "view_asset")
    shop.site_a.users.add(user)
    client.force_login(user)
    response = client.post(NEW, shop.values(action="submit", attachments=[png()]))
    assert response.status_code == 403
    assert not RepairRequest.objects.exists()
    assert not Attachment.objects.exists()


def test_sender_cannot_create_order_by_post(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine, created_by=shop.sender)
    client.force_login(shop.sender)
    response = client.post(url(req), payload(client, req, action="create_order"))
    assert response.status_code == 403
    assert not WorkOrder.objects.exists()
    with pytest.raises(PermissionDenied):
        create_work_order_from(req, by=shop.sender)


@pytest.mark.fr("FR-001")
def test_files_of_another_site_cannot_be_downloaded(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.foreign)
    file = Attachment.objects.create(
        target=req,
        file=SimpleUploadedFile("mat.png", b"x"),
        name="mat.png",
        size=1,
        uploaded_by=shop.fixer,
    )
    client.force_login(shop.fixer)
    assert client.get(f"/attachments/{file.pk}/").status_code == 404
    assert client.get(f"/chatter/repairrequest/{req.pk}/").status_code == 404


@pytest.mark.fr("FR-070")
def test_export_and_history_keep_sites_apart(client: Client, shop: Shop) -> None:
    make_repair_request(shop.machine, "Của Site A")
    make_repair_request(shop.foreign, "Của Site B")
    client.force_login(shop.sender)

    def exported(query: str) -> str:
        response: Any = client.get(f"/lists/repair-requests/export/?{query}")
        assert response.status_code == 200
        body = b"".join(response) if response.streaming else response.content
        sheet: Any = load_workbook(BytesIO(body)).active
        return " ".join(str(cell) for row in sheet.values for cell in row)

    everything = exported("")
    assert "Của Site A" in everything
    assert "Của Site B" not in everything
    assert "Lò hơi" not in everything
    assert "Của Site B" not in exported(f"asset={shop.foreign.pk}")
    assert client.get(f"/assets/{shop.foreign.pk}/tabs/history/").status_code == 404


@pytest.mark.fr("FR-070")
@pytest.mark.parametrize(("asset", "person"), [("Lò hơi", "Lê Thị Trực"), ("MN-01", "Đã nghỉ")])
def test_import_refuses_hidden_asset_and_retired_person(
    client: Client, shop: Shop, asset: str, person: str
) -> None:
    Employee.objects.create(name="Đã nghỉ", active=False)
    client.force_login(shop.sender)
    text = (
        "Tài sản,Tên,Nội dung bất thường,Loại lỗi/mảng bảo trì,Ngày phát sinh,Người phát hiện\n"
        f"{asset},Rò dầu,Dầu loang,Phần Điện,02-05-2026 08:00,{person}\n"
    )
    file = SimpleUploadedFile("x.csv", text.encode("utf-8-sig"))
    preview = client.post("/import/repair-requests/", {"file": file})
    assert preview.context["table"].error_count == 1
    assert not RepairRequest.objects.exists()


@two_connections
def test_tree_is_locked_before_the_request(shop: Shop) -> None:
    """Trang yêu cầu khoá cây rồi mới khoá yêu cầu; tạo phiếu đi ngược thứ tự là khoá chéo."""
    req = make_repair_request(shop.machine)

    def page_save() -> None:
        lock_asset_tree()
        wait_until_blocked()
        lock_request(req.pk)

    def press() -> None:
        create_work_order_from(req, by=shop.fixer)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(in_own_session, step) for step in (page_save, press)]
        assert [future.result(timeout=30) for future in futures] == [None, None]
    assert state_of(req) == State.REQUESTED


@pytest.mark.fr("FR-001")
def test_lock_request_stays_inside_the_site(shop: Shop) -> None:
    """Tài sản có thể vừa sang Site khác sau khi view đã kiểm."""
    foreign = make_repair_request(shop.foreign)
    with pytest.raises(RepairRequest.DoesNotExist):
        lock_request(foreign.pk, shop.fixer)


@pytest.mark.fr("FR-020")
@two_connections
def test_file_sent_while_order_is_made_is_refused(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(shop.sender)
    errors = overlap(
        lambda: create_work_order_from(req, by=shop.fixer),
        lambda: client.post(f"/chatter/repairrequest/{req.pk}/attach/", {"file": png()}),
    )
    assert errors == [None, None]
    assert state_of(req) == State.REQUESTED
    assert not Attachment.objects.exists()


def test_nonsense_original_is_just_a_stale_page(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(shop.fixer)
    response = client.post(url(req), {"original": "[" * 100000, "guidance": "x"})
    assert "vừa được người khác sửa" in response.content.decode()
