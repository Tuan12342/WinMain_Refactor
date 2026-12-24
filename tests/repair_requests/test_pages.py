from __future__ import annotations

import json
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from apps.accounts.models import Employee
from apps.catalogs.models import Part, Uom
from apps.core.lists.definition import find_list
from apps.core.models import Attachment, ChangeLog
from apps.repair_requests.forms import MAX_FILES, RepairRequestDraftForm, RepairRequestForm
from apps.repair_requests.models import RepairRequest
from apps.repair_requests.services import create_work_order_from
from apps.repair_requests.states import State
from tests.factories import (
    UserFactory,
    grant_role,
    make_asset,
    make_repair_request,
    make_work_order,
)
from tests.scoping import assert_form_rejects_foreign_ids, assert_url_isolated
from tests.workorders.test_order_form import PNG

from .conftest import Shop, grant, state_of

pytestmark = pytest.mark.django_db
NEW = "/repair-requests/new/"


def url(req: RepairRequest) -> str:
    return f"/repair-requests/{req.pk}/"


def payload(client: Client, req: RepairRequest, **changes: Any) -> dict[str, Any]:
    """Đúng những gì trình duyệt gửi khi người dùng mở trang rồi sửa `changes`."""
    context = client.get(url(req)).context
    data: dict[str, Any] = {"version": context["version"], "original": context["original"]}
    original: dict[str, Any] = json.loads(context["original"] or "{}")
    return data | original | changes


def png(name: str = "a.png") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, PNG)


@pytest.mark.fr("FR-022")
def test_send_with_photos(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    page = client.get(NEW)
    assert page.context["form"].initial["detected_by"] == shop.worker
    data = shop.values(action="submit", attachments=[png(), png("b.png")])
    response = client.post(NEW, data)
    req = RepairRequest.objects.get()
    assert response["Location"] == url(req)
    assert (req.state, req.created_by) == (State.NEW, shop.sender)
    assert Attachment.objects.for_object(req).count() == 2


def test_save_as_draft(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    client.post(NEW, shop.values(action="save"))
    assert RepairRequest.objects.get().state == State.DRAFT


@pytest.mark.fr("FR-021")
def test_required_fields(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    response = client.post(NEW, {"action": "submit"})
    assert response.status_code == 200
    assert set(response.context["form"].errors) == {
        "asset",
        "name",
        "arising_at",
        "detected_by",
        "error_type",
        "detail",
    }
    # Lưu nháp cũng cần đủ, giống site cũ.
    client.post(NEW, shop.values(action="save", detail=""))
    assert not RepairRequest.objects.exists()


def test_bad_files_are_refused(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    fake = SimpleUploadedFile("a.png", b"<script>")
    many = [png() for _ in range(MAX_FILES + 1)]
    for files in ([png(), fake], many):
        response = client.post(NEW, shop.values(attachments=files))
        assert "attachments" in response.context["form"].errors
    # Ô khác sai thì nhắc chọn lại file, vì trình duyệt không giữ.
    response = client.post(NEW, shop.values(name="", attachments=[png()]))
    assert "Chọn lại file" in response.content.decode()
    assert not RepairRequest.objects.exists()
    assert not Attachment.objects.exists()


def test_sender_without_employee_record(client: Client, shop: Shop) -> None:
    guest = grant_role(UserFactory.create(), "guest")
    shop.site_a.users.add(guest)
    client.force_login(guest)
    assert client.get(NEW).context["form"].initial["detected_by"] is None
    response = client.post(NEW, shop.values(detected_by=""))
    assert set(response.context["form"].errors) == {"detected_by"}


@pytest.mark.fr("FR-001")
def test_pages_are_isolated(client: Client, shop: Shop) -> None:
    own, foreign = make_repair_request(shop.machine), make_repair_request(shop.foreign)
    user = grant(shop.fixer, "wor_enter_parts")
    for path in ("", "lines/parts/"):
        assert_url_isolated(client, user, url(own) + path, url(foreign) + path)
    assert client.post(f"{url(foreign)}lines/parts/1/", {}).status_code == 404
    for form in (
        lambda data: RepairRequestDraftForm(data, user=shop.fixer),
        lambda data: RepairRequestForm(
            data, user=shop.fixer, instance=make_repair_request(shop.machine, state=State.DRAFT)
        ),
    ):
        assert_form_rejects_foreign_ids(form, {type(shop.foreign): shop.foreign})


def test_view_only_user_cannot_save(client: Client, shop: Shop) -> None:
    viewer = grant(UserFactory.create(), "view_repairrequest", "view_asset")
    shop.site_a.users.add(viewer)
    req = make_repair_request(shop.machine)
    client.force_login(viewer)
    assert client.get(url(req)).context["form"] is None
    assert client.post(url(req), {"action": "cancel"}).status_code == 403
    assert client.get(NEW).status_code == 403


@pytest.mark.fr("FR-022")
def test_sender_and_resolver_see_different_inputs(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    resolver_only = {"assignee", "planned_start", "planned_end", "guidance", "treatment_notes"}
    client.force_login(shop.sender)
    sender_fields = set(client.get(url(req)).context["form"].fields)
    assert not sender_fields & resolver_only
    client.post(url(req), payload(client, req, guidance="Tự thêm", downtime_from=""))
    client.force_login(shop.fixer)
    assert set(client.get(url(req)).context["form"].fields) == sender_fields | resolver_only
    assert client.post(url(req), payload(client, req, treatment_notes="Đã xem")).status_code == 302
    req.refresh_from_db()
    assert (req.guidance, req.treatment_notes) == ("", "Đã xem")


@pytest.mark.fr("FR-020")
@pytest.mark.parametrize("state", State.values)
def test_server_ignores_locked_values(client: Client, shop: Shop, state: str) -> None:
    req = make_repair_request(shop.machine, state=state)
    client.force_login(shop.fixer)
    sent = {"name": "Tên mới", "detail": "Mới", "guidance": "Hướng dẫn mới"}
    client.post(url(req), payload(client, req, **sent))
    req.refresh_from_db()
    assert (req.name == "Tên mới") == (req.detail == "Mới") == (state == State.DRAFT)
    assert (req.guidance == "Hướng dẫn mới") == (state in {State.DRAFT, State.NEW})


@pytest.mark.fr("FR-071")
def test_edit_then_create_order_in_one_step(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(shop.fixer)
    data = payload(client, req, guidance="Siết bu lông", action="create_order")
    page = client.post(url(req), data, follow=True)
    req.refresh_from_db()
    order = req.work_order
    assert order.description == "Siết bu lông"
    body = page.content.decode()
    assert f"/work-orders/{order.pk}/" in body
    assert f"Đã tạo phiếu {order.code}" in body
    assert page.context["form"] is None
    fields = set(ChangeLog.objects.for_object(req).values_list("field", flat=True))
    assert fields == {"guidance", "state", "work_order"}
    assert url(req) in client.get(f"/work-orders/{order.pk}/").content.decode()


def test_failed_action_does_not_save_the_form(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(shop.fixer)
    for action in ("submit", "khong-co"):
        page = client.post(url(req), payload(client, req, guidance="Nháp", action=action))
        assert page.context["problems"]
    client.force_login(shop.sender)
    response = client.post(url(req), payload(client, req, action="cancel"))
    assert response.status_code == 403
    req.refresh_from_db()
    assert (req.guidance, req.state) == ("", State.NEW)


def test_stale_page_keeps_both_edits(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(shop.fixer)
    mine = payload(client, req, guidance="Của tôi")
    client.post(url(req), payload(client, req, treatment_notes="Của người khác"))
    page = client.post(url(req), mine)
    assert "vừa được người khác sửa" in page.content.decode()
    form = page.context["form"]
    assert form["guidance"].value() == "Của tôi"
    assert form["treatment_notes"].value() == "Của người khác"


def test_stale_page_names_values_lost_to_a_lock(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(shop.fixer)
    mine = payload(client, req, guidance="Mất")
    create_work_order_from(req, by=shop.fixer)
    body = client.post(url(req), mine).content.decode()
    assert "giá trị bạn nhập không dùng được: Hướng dẫn công việc." in body
    req.refresh_from_db()
    assert req.guidance == ""


def test_fields_unlocked_meanwhile_are_not_wiped(client: Client, shop: Shop) -> None:
    """Mở trang lúc chờ duyệt; người khác đưa về nháp nên các ô vốn khoá nay mở ra."""
    req = make_repair_request(shop.machine, code="YC-7")
    client.force_login(shop.fixer)
    mine = payload(client, req, guidance="Của tôi")
    client.post(url(req), payload(client, req, action="to_draft"))
    page = client.post(url(req), mine)
    form = page.context["form"]
    assert form["code"].value() == "YC-7"
    assert form["name"].value() == "Bơm rung mạnh"


@pytest.mark.fr("FR-001")
def test_hidden_related_assets_stay_hidden_and_kept(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    near = make_asset("Bơm gần", shop.site_a.root)
    req.related_assets.set([shop.foreign, near])
    client.force_login(shop.fixer)
    body = client.get(url(req)).content.decode()
    assert "Bơm gần" in body
    assert "Lò hơi" not in body
    client.post(url(req), payload(client, req, related_assets=[]))
    assert list(req.related_assets.all()) == [shop.foreign]
    RepairRequest.objects.filter(pk=req.pk).update(state=State.CLOSED)
    assert "Lò hơi" not in client.get(url(req)).content.decode()


@pytest.mark.fr("FR-001")
def test_links_to_the_other_side_respect_site(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    order = make_work_order(shop.foreign, "PHIẾU-MẬT", repair_request=req)
    client.force_login(shop.fixer)
    assert order.code not in client.get(url(req)).content.decode()
    foreign = make_repair_request(shop.foreign, "YÊU-CẦU-MẬT")
    order = make_work_order(shop.machine, repair_request=foreign)
    assert "YÊU-CẦU-MẬT" not in client.get(f"/work-orders/{order.pk}/").content.decode()


@pytest.mark.fr("FR-074")
def test_parts_need_their_own_permission(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    part = Part.objects.create(name="Vòng bi", price=5000, uom=Uom.objects.create(name="Cái"))
    lines = f"{url(req)}lines/parts/"
    line = {"part": part.pk, "quantity": "2", "price": "5000", "uom": part.uom_id}
    client.force_login(shop.fixer)
    assert client.post(lines, line).status_code == 403
    client.force_login(grant(shop.sender, "wor_enter_parts"))
    filled = client.post(lines, {"fill": "1", "part": part.pk})
    assert filled.context["panel"].form["price"].value() == 5000
    client.post(lines, line)
    saved = req.parts.get()
    edited = line | {"quantity": "3", "line_version": saved.updated_at.isoformat()}
    client.post(f"{lines}{saved.pk}/", edited)
    saved.refresh_from_db()
    assert saved.quantity == 3
    RepairRequest.objects.filter(pk=req.pk).update(state=State.REQUESTED)
    locked = client.post(f"{lines}{saved.pk}/", {"action": "delete"})
    assert "đã khoá" in locked.content.decode()
    assert req.parts.count() == 1


def test_files_locked_after_the_order_is_made(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    for state, count in ((State.NEW, 1), (State.REQUESTED, 0)):
        req = make_repair_request(shop.machine, state=state)
        client.post(f"/chatter/repairrequest/{req.pk}/attach/", {"file": png()})
        assert Attachment.objects.for_object(req).count() == count


@pytest.mark.fr("FR-070")
def test_list_filters_groups_and_chart(client: Client, shop: Shop) -> None:
    mine = make_repair_request(shop.machine, "Của tôi", detected_by=shop.worker)
    mine.email_recipients.add(shop.worker, Employee.objects.create(name="B"))
    make_repair_request(shop.machine, "Đã đóng", state=State.CLOSED)
    make_repair_request(shop.foreign, "SITE-KHÁC")
    client.force_login(shop.sender)
    base = "/lists/repair-requests/"

    def shown(query: str) -> set[str]:
        body = client.get(f"{base}?view=list&{query}").content.decode()
        return {name for name in ("Của tôi", "Đã đóng", "SITE-KHÁC") if f">{name}</a>" in body}

    assert shown("") == {"Của tôi", "Đã đóng"}
    recipient = f"email_recipients={shop.worker.pk}"
    for query in ("preset=mine", "preset=waiting", "state=new", recipient):
        assert shown(query) == {"Của tôi"}, query
    assert shown("preset=assigned") == set()
    definition = find_list("repair-requests")
    assert definition is not None
    assert [group.label for group in definition.group_bys] == [
        "Ngày phát sinh",
        "Người phát hiện",
        "Loại lỗi/mảng bảo trì",
        "Tình trạng",
        "Tài sản",
    ]
    for group in definition.group_bys:
        assert client.get(f"{base}?view=list&group={group.key}").status_code == 200
    grouped = client.get(f"{base}?view=list&group=state").content.decode()
    assert State.NEW.label in grouped
    assert client.get(f"{base}?view=chart").status_code == 200
    assert client.get(f"{base}export/").status_code == 200


@pytest.mark.fr("FR-070")
def test_import_makes_drafts(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    text = (
        "Tài sản,Tên,Nội dung bất thường,Loại lỗi/mảng bảo trì,Ngày phát sinh,Người phát hiện\n"
        "MN-01,Rò dầu,Dầu loang,Phần Điện,02-05-2026 08:00,Lê Thị Trực\n"
    )
    file = SimpleUploadedFile("x.csv", text.encode("utf-8-sig"))
    preview = client.post("/import/repair-requests/", {"file": file})
    assert preview.context["table"].error_count == 0, preview.context["table"].rows[0].errors
    confirm = {"content": preview.context["content"], "token": preview.context["token"]}
    client.post("/import/repair-requests/", confirm)
    assert state_of(RepairRequest.objects.get(name="Rò dầu")) == State.DRAFT


def test_menu_follows_the_role(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    page = client.get("/").content.decode()
    assert "Gửi yêu cầu" in page
    assert "Giải quyết yêu cầu" not in page
    client.force_login(shop.fixer)
    assert "Giải quyết yêu cầu" in client.get("/").content.decode()


@pytest.mark.fr("FR-015")
def test_asset_history_lists_requests(client: Client, shop: Shop) -> None:
    req = make_repair_request(shop.machine)
    client.force_login(shop.sender)
    page = client.get(f"/assets/{shop.machine.pk}/tabs/history/").content.decode()
    assert url(req) in page


def test_ancient_dates_are_refused_everywhere(client: Client, shop: Shop) -> None:
    """Một dòng có năm 0001 từng làm danh sách báo lỗi 500."""
    ancient = "0001-01-01T00:00"
    client.force_login(shop.sender)
    response = client.post(NEW, shop.values(arising_at=ancient, action="save"))
    assert set(response.context["form"].errors) == {"arising_at"}
    client.force_login(shop.fixer)
    req = make_repair_request(shop.machine)
    page = client.post(url(req), payload(client, req, downtime_from=ancient))
    assert "downtime_from" in page.context["form"].errors
    order = {"name": "Thay dầu", "asset": shop.machine.pk, "planned_start": ancient}
    page = client.post("/work-orders/new/", order)
    assert "planned_start" in page.context["form"].errors
    text = (
        "Tài sản,Tên,Nội dung bất thường,Loại lỗi/mảng bảo trì,Ngày phát sinh,Người phát hiện\n"
        "MN-01,Rò dầu,Dầu loang,Phần Điện,01-01-0001 00:00,Lê Thị Trực\n"
    )
    file = SimpleUploadedFile("x.csv", text.encode("utf-8-sig"))
    preview = client.post("/import/repair-requests/", {"file": file})
    assert preview.context["table"].error_count == 1


def test_failed_send_leaves_no_file_on_disk(
    client: Client, shop: Shop, monkeypatch: pytest.MonkeyPatch, settings: Any
) -> None:
    client.force_login(shop.sender)
    create = Attachment.objects.create
    made: list[Attachment] = []

    def fail_on_second(**values: Any) -> Attachment:
        if made:
            raise OSError("đĩa đầy")
        made.append(create(**values))
        return made[0]

    monkeypatch.setattr(Attachment.objects, "create", fail_on_second)
    with pytest.raises(OSError, match="đĩa đầy"):
        client.post(NEW, shop.values(attachments=[png(), png("b.png")]))
    assert made
    assert not RepairRequest.objects.exists()
    assert [path for path in settings.MEDIA_ROOT.rglob("*") if path.is_file()] == []


def test_clear_box_is_ignored(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    data = shop.values(**{"attachments-clear": "on"}, attachments=[png()])
    assert client.post(NEW, data).status_code == 302


def test_sender_sees_notes_left_on_a_returned_draft(client: Client, shop: Shop) -> None:
    client.force_login(shop.sender)
    empty = make_repair_request(shop.machine, state=State.DRAFT)
    noted = make_repair_request(shop.machine, state=State.DRAFT, treatment_notes="Cần ảnh rõ hơn")
    assert "Ý kiến xử lý" not in client.get(url(empty)).content.decode()
    assert "Cần ảnh rõ hơn" in client.get(url(noted)).content.decode()
