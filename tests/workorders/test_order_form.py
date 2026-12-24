from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone

from apps.accounts.models import Employee, User
from apps.assets.models import Project
from apps.core.models import ChangeLog, DocumentCounter, GeneralSetting
from apps.workorders import services
from apps.workorders.durations import duration_text
from apps.workorders.field_locks import locked_fields
from apps.workorders.forms import WorkOrderDraftForm, WorkOrderForm
from apps.workorders.models import DowntimeHistory, WorkOrder
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, make_asset, make_site, make_work_order

from .conftest import Plant, noon
from .rules import LOCKS, STATUSES

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-031")]
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def payload(order: WorkOrder, user: User, **changes: Any) -> dict[str, Any]:
    """Đúng những gì trình duyệt gửi khi mở form rồi bấm Lưu, cộng các thay đổi."""
    order = WorkOrder.objects.select_related("status", "asset").get(pk=order.pk)
    form = WorkOrderForm(instance=order, user=user)
    data: dict[str, Any] = {"shown": ",".join(form.fields)}
    for bound in form:
        value = bound.value()
        if value is None or value is False or bound.name == "image":
            continue
        if isinstance(value, datetime):
            value = f"{timezone.localtime(value) if value.tzinfo else value:%Y-%m-%dT%H:%M}"
        data[bound.name] = (
            [getattr(v, "pk", v) for v in value] if isinstance(value, list) else value
        )
    return data | {"version": order.updated_at.isoformat()} | changes


def save(client: Client, order: WorkOrder, user: User, **changes: Any) -> Any:
    client.force_login(user)
    return client.post(f"/work-orders/{order.pk}/", payload(order, user, **changes))


@pytest.mark.parametrize("status", STATUSES)
def test_field_locks_matrix(status: int) -> None:
    assert locked_fields(status) == {name for name, codes in LOCKS.items() if status in codes}


@pytest.mark.parametrize("status", STATUSES)
def test_server_ignores_values_sent_for_locked_fields(
    client: Client, plant: Plant, status: int
) -> None:
    order = make_work_order(plant.machine, "Tên cũ", status, overview="cũ", supplier=None)
    sent = {"name": "Tên mới", "overview": "mới", "progress": "55", "cause": "Mòn"}
    assert save(client, order, plant.manager, **sent).status_code == 302
    order.refresh_from_db()
    for name, value in sent.items():
        changed = str(getattr(order, name)).removesuffix(".00") == value
        assert changed == (status not in LOCKS[name]), name


def test_locked_fields_are_text_not_inputs(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, "Thay phớt", Status.DONE)
    client.force_login(plant.manager)
    page = client.get(f"/work-orders/{order.pk}/").content.decode()
    assert 'name="name"' not in page
    assert 'name="overview"' not in page
    assert 'name="cause"' in page


@pytest.mark.fr("FR-033")
@pytest.mark.parametrize(
    ("first", "last"),
    [("planned_start", "planned_end"), ("actual_start", "actual_end"),
     ("downtime_from", "downtime_to")],
)  # fmt: skip
def test_end_before_start_rejected(client: Client, plant: Plant, first: str, last: str) -> None:
    order = make_work_order(plant.machine, status=Status.DRAFT)
    dates = {first: "2026-05-02T08:00", last: "2026-05-01T08:00"}
    response = save(client, order, plant.manager, name="Giữ tôi lại", **dates)
    assert response.status_code == 200
    assert last in response.context["form"].errors
    assert "Giữ tôi lại" in response.content.decode()
    order.refresh_from_db()
    assert getattr(order, first) is None
    if first != "planned_start":
        with pytest.raises(IntegrityError), transaction.atomic():
            WorkOrder.objects.filter(pk=order.pk).update(**{first: noon(), last: noon(-1)})


@pytest.mark.fr("FR-033")
def test_downtime_fields_required_when_linked(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.IN_PROGRESS)
    response = save(client, order, plant.manager, records_downtime="on")
    errors = set(response.context["form"].errors)
    assert errors == {"downtime_from", "downtime_to", "repair_time"}
    assert response.context["active_tab"] == "general"


def test_concurrent_edit_keeps_typed_data(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.DRAFT)
    mine = payload(order, plant.manager, overview="Của tôi")
    save(client, order, plant.manager, overview="Của người khác")
    response = client.post(f"/work-orders/{order.pk}/", mine)
    page = response.content.decode()
    assert "Phiếu vừa được người khác sửa" in page
    assert "Của tôi" in page
    order.refresh_from_db()
    assert order.overview == "Của người khác"


def test_failed_transition_does_not_save_the_form(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.IN_PROGRESS)
    response = save(client, order, plant.manager, overview="Nháp", action="request_close")
    assert "ngày kết thúc thực tế" in response.content.decode()
    order.refresh_from_db()
    assert order.overview == ""


@pytest.mark.fr("FR-071")
def test_edit_is_logged_once_and_only_when_changed(client: Client, plant: Plant) -> None:
    order = plant.orders[1]
    make_order_draft(order)
    assert save(client, order, plant.manager).status_code == 302
    assert not ChangeLog.objects.for_object(order).exists()
    save(client, order, plant.manager, overview="Kiểm tra trước")
    (log,) = ChangeLog.objects.for_object(order)
    assert (log.field, log.old_value, log.new_value) == ("overview", "", "Kiểm tra trước")


def make_order_draft(order: WorkOrder) -> None:
    draft = type(order.status).objects.get(code=Status.DRAFT)
    WorkOrder.objects.filter(pk=order.pk).update(status=draft)


def test_view_only_user_cannot_save(client: Client, plant: Plant) -> None:
    guest = grant_role(UserFactory.create(), "guest")
    plant.site_a.users.add(guest)
    order = plant.orders[2]
    client.force_login(guest)
    page = client.get(f"/work-orders/{order.pk}/")
    assert page.context["form"] is None
    data = {"name": "X", "version": order.updated_at.isoformat()}
    assert client.post(f"/work-orders/{order.pk}/", data).status_code == 403


def test_image_is_checked_and_served_with_permission(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.DRAFT)
    fake = SimpleUploadedFile("a.png", b"<script>")
    assert "image" in save(client, order, plant.manager, image=fake).context["form"].errors
    document = SimpleUploadedFile("a.pdf", b"%PDF-1.7")
    assert "image" in save(client, order, plant.manager, image=document).context["form"].errors
    assert (
        save(client, order, plant.manager, image=SimpleUploadedFile("a.png", PNG)).status_code
        == 302
    )
    url = f"/work-orders/{order.pk}/image/"
    served = client.get(url)
    assert served["Content-Type"] == "image/png"
    assert b"".join(served.streaming_content) == PNG  # type: ignore[attr-defined]
    outsider = grant_role(UserFactory.create(), "maintenance_manager")
    client.force_login(outsider)
    assert client.get(url).status_code == 404
    save(client, order, plant.manager, clear_image="on")
    assert client.get(url).status_code == 404


@pytest.mark.fr("FR-001")
def test_related_asset_moved_to_other_site_is_hidden(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.DRAFT)
    near = make_asset("Bơm gần", plant.site_a.root)
    order.related_assets.set([plant.foreign, near])
    client.force_login(plant.manager)
    page = client.get(f"/work-orders/{order.pk}/").content.decode()
    assert "Bơm gần" in page
    assert "Lò hơi" not in page
    save(client, order, plant.manager, related_assets=[])
    assert list(order.related_assets.all()) == [plant.foreign]
    assert not ChangeLog.objects.for_object(order).filter(new_value__contains="Lò hơi").exists()


@pytest.mark.fr("FR-001")
def test_approver_limited_to_site_members(client: Client, plant: Plant, admin: User) -> None:
    member = UserFactory.create(username="cungsite")
    plant.site_a.users.add(member)
    UserFactory.create(username="nguoingoai")
    plant.site_b.users.add(User.objects.get(username="nguoingoai"))

    def form_errors(user: User) -> Any:
        data = {"name": "A", "asset": plant.machine.pk, "approver": user.pk}
        return WorkOrderDraftForm(data, user=plant.manager).errors.get("approver")

    assert form_errors(member) is None
    assert form_errors(admin) is None
    outsider = User.objects.get(username="nguoingoai")
    missing = User(pk=999999)
    assert form_errors(outsider) == form_errors(missing) is not None

    client.force_login(plant.manager)

    def csv_errors(name: str) -> list[str]:
        text = f"Tên,Tài sản,Người nghiệm thu\nA,MN-01,{name}\n"
        file = SimpleUploadedFile("x.csv", text.encode("utf-8-sig"))
        page = client.post("/import/work-orders/", {"file": file})
        found: list[str] = page.context["table"].rows[0].errors
        return [error.replace(name, "?") for error in found]

    assert csv_errors("cungsite") == []
    assert csv_errors("quantri") == []
    assert csv_errors("nguoingoai") == csv_errors("khongcoai") != []


@pytest.mark.fr("FR-001")
def test_child_site_order_accepts_parent_site_project(client: Client, plant: Plant) -> None:
    worker = grant_role(UserFactory.create(), "maintenance_manager")
    make_site("Site con", plant.machine, worker)
    project = Project.objects.get(name="Dự án A")
    order = make_work_order(plant.machine, status=Status.DRAFT, project=project)
    client.force_login(worker)
    assert "Dự án A" in client.get(f"/work-orders/{order.pk}/").content.decode()
    # Sửa ô khác không làm mất dự án của Site cha.
    assert save(client, order, worker, overview="Mới").status_code == 302
    order.refresh_from_db()
    assert (order.project, order.overview) == (project, "Mới")


@pytest.mark.fr("FR-030")
def test_create_screen_makes_a_draft(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    assert client.get("/work-orders/new/").status_code == 200
    response = client.post("/work-orders/new/", {"name": "Thay xích", "asset": plant.machine.pk})
    order = WorkOrder.objects.select_related("status").get(name="Thay xích")
    assert response["Location"] == f"/work-orders/{order.pk}/"
    assert (order.status.code, order.created_by) == (Status.DRAFT, plant.manager)
    foreign = {"name": "Lạ", "asset": plant.foreign.pk}
    assert client.post("/work-orders/new/", foreign).status_code == 200
    assert not WorkOrder.objects.filter(name="Lạ").exists()


@pytest.mark.fr("FR-030")
def test_code_continues_across_year(plant: Plant, monkeypatch: pytest.MonkeyPatch) -> None:
    DocumentCounter.objects.filter(key=services.COUNTER).update(last_value=41)
    codes = []
    for year in (2026, 2027):
        moment = timezone.make_aware(datetime(year, 1, 1, 0, 30))
        monkeypatch.setattr("apps.workorders.services.timezone.now", lambda moment=moment: moment)
        codes.append(make_work_order(plant.machine).code)
    assert codes == ["WO2600042", "WO2700043"]


@pytest.mark.fr("FR-034")
def test_durations_follow_the_general_setting(client: Client, plant: Plant) -> None:
    start = noon()
    assert duration_text(start, start + timedelta(minutes=90), "hours") == "1.5 giờ"
    assert duration_text(start, start + timedelta(minutes=90), "minutes") == "90 phút"
    assert duration_text(start, None, "hours") == ""
    order = make_work_order(
        plant.machine, planned_start=start, planned_end=start + timedelta(hours=2)
    )
    client.force_login(plant.manager)
    data = {"unit_of_time": "minutes"}
    assert client.post("/settings/", data).status_code == 302
    assert GeneralSetting.objects.count() == 1
    assert "120 phút" in client.get(f"/work-orders/{order.pk}/").content.decode()
    staff = grant_role(UserFactory.create(), "maintenance_staff")
    client.force_login(staff)
    assert client.get("/settings/").status_code == 403


def test_fields_unlocked_meanwhile_are_not_wiped(client: Client, plant: Plant) -> None:
    """Mở trang lúc phiếu ở Mở, người khác chuyển sang Đang thực hiện và nhập ngày dừng máy."""
    order = make_work_order(plant.machine, status=Status.OPEN)
    mine = payload(order, plant.manager, overview="Của tôi")
    running = type(order.status).objects.get(code=Status.IN_PROGRESS)
    order = WorkOrder.objects.get(pk=order.pk)
    order.status, order.records_downtime = running, True
    order.downtime_from, order.downtime_to, order.repair_time = noon(-1), noon(), Decimal(2)
    order.save()
    client.force_login(plant.manager)
    refused = client.post(f"/work-orders/{order.pk}/", mine)
    assert "Phiếu vừa được người khác sửa" in refused.content.decode()
    again = mine | {"version": refused.context["version"], "shown": refused.context["shown"]}
    assert client.post(f"/work-orders/{order.pk}/", again).status_code == 302
    order.refresh_from_db()
    assert (order.records_downtime, order.downtime_from, order.repair_time) == (True, noon(-1), 2)
    assert order.overview == "Của tôi"


def test_values_lost_to_a_new_lock_are_named(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.IN_PROGRESS)
    mine = payload(order, plant.manager, overview="Mất")
    order = WorkOrder.objects.get(pk=order.pk)
    order.status = type(order.status).objects.get(code=Status.WAITING_CLOSE)
    order.save()
    client.force_login(plant.manager)
    page = client.post(f"/work-orders/{order.pk}/", mine).content.decode()
    assert "bị khoá, giá trị bạn nhập không dùng được" in page
    assert "Tổng quan" in page


@pytest.mark.fr("FR-001")
def test_moving_an_order_to_another_site_hides_the_old_names(client: Client, plant: Plant) -> None:
    plant.site_b.users.add(plant.manager)
    project = Project.objects.get(name="Dự án A")
    order = make_work_order(plant.machine, status=Status.DRAFT, project=project)
    changes = {"asset": plant.foreign.pk, "project": ""}
    assert save(client, order, plant.manager, **changes).status_code == 302
    logs = {log.field: log for log in ChangeLog.objects.for_object(order)}
    assert set(logs) == {"asset", "project"}
    text = " ".join(log.old_value for log in logs.values())
    assert "Máy nghiền" not in text
    assert "Dự án A" not in text
    assert "Lò hơi" in logs["asset"].new_value


@pytest.mark.fr("FR-036")
def test_cause_edited_after_closing_reaches_the_history(client: Client, plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.DONE)
    row = DowntimeHistory.objects.create(
        work_order=order, downtime_from=noon(-1), downtime_to=noon()
    )
    save(client, order, plant.manager, cause="Mòn bi")
    row.refresh_from_db()
    assert row.cause == "Mòn bi"


def test_forms_offer_only_active_people(client: Client, plant: Plant) -> None:
    Employee.objects.create(name="Người đã nghỉ", active=False)
    client.force_login(plant.manager)
    found = {
        key: [item["text"] for item in client.get(f"/lookup/{key}/?q=nghỉ").json()["items"]]
        for key in ("employees", "active-employees")
    }
    assert len(found["employees"]) == 1
    assert found["active-employees"] == []


def test_replaced_image_is_removed_from_disk(
    client: Client, plant: Plant, django_capture_on_commit_callbacks: Any
) -> None:
    order = make_work_order(plant.machine, status=Status.DRAFT)
    save(client, order, plant.manager, image=SimpleUploadedFile("a.png", PNG))
    order.refresh_from_db()
    old = order.image.name
    with django_capture_on_commit_callbacks(execute=True):
        save(client, order, plant.manager, image=SimpleUploadedFile("b.png", PNG))
    order.refresh_from_db()
    assert not default_storage.exists(str(old))
    assert default_storage.exists(str(order.image.name))
