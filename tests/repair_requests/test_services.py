from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.accounts.models import Employee, User
from apps.assets.models import Asset
from apps.assets.relocation import relocate
from apps.assets.services import delete_asset
from apps.catalogs.models import Part, Priority, Uom
from apps.core.models import ChangeLog, GeneralSetting
from apps.repair_requests.models import RepairRequest, RepairRequestPart
from apps.repair_requests.notifications import recipients
from apps.repair_requests.services import (
    RUN,
    back_to_draft,
    cancel,
    create_work_order_from,
    submit,
)
from apps.repair_requests.states import DRAFT_ONLY, State, is_locked
from apps.workorders.models import WorkOrder, WorkOrderPart
from apps.workorders.statuses import Status
from apps.workorders.transitions import apply
from tests.assets.races import overlap
from tests.factories import UserFactory, grant_role, grant_workflow, make_asset, make_repair_request

from .conftest import FIELDS, Shop, state_of

pytestmark = pytest.mark.django_db

ACTIONS = {
    "submit": (State.DRAFT, State.NEW),
    "to_draft": (State.NEW, State.DRAFT),
    "cancel": (State.NEW, State.CANCELED),
    "create_order": (State.NEW, State.REQUESTED),
}


@pytest.mark.fr("FR-020")
@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("state", State.values)
def test_transition_matrix(shop: Shop, state: str, action: str) -> None:
    req = make_repair_request(shop.machine, state=state)
    source, target = ACTIONS[action]
    if state == source:
        RUN[action](req, by=shop.fixer)
        assert state_of(req) == target
        assert ChangeLog.objects.for_object(req).filter(field="state").count() == 1
    else:
        with pytest.raises(ValidationError):
            RUN[action](req, by=shop.fixer)
        assert state_of(req) == state
        assert not WorkOrder.objects.exists()


@pytest.mark.fr("FR-074")
@pytest.mark.parametrize(
    ("role", "resolves"),
    [
        ("guest", False),
        ("production_staff", False),
        ("executive", False),
        ("maintenance_staff", True),
        ("maintenance_manager", True),
    ],
)
def test_only_maintenance_staff_resolve(shop: Shop, role: str, resolves: bool) -> None:
    user = grant_role(UserFactory.create(), role)
    submit(make_repair_request(shop.machine, state=State.DRAFT), by=user)
    for action in (cancel, create_work_order_from, back_to_draft):
        req = make_repair_request(shop.machine)
        if resolves:
            action(req, by=user)
        else:
            with pytest.raises(PermissionDenied):
                action(req, by=user)
            assert state_of(req) == State.NEW


def test_sender_takes_back_only_their_own_request(shop: Shop) -> None:
    mine = make_repair_request(shop.machine, created_by=shop.sender)
    back_to_draft(mine, by=shop.sender)
    assert state_of(mine) == State.DRAFT


@pytest.mark.fr("FR-020")
def test_locks_by_state() -> None:
    names = {*FIELDS, "files", "parts"}
    for state in State.values:
        opened = {name for name in names if not is_locked(name, state)}
        expected = {State.DRAFT: names, State.NEW: names - DRAFT_ONLY}.get(State(state), set())
        assert opened == expected, state
    assert {"asset", "name", "code", "arising_at", "detected_by", "detail"} == DRAFT_ONLY


@pytest.mark.fr("FR-021")
def test_submit_refuses_blank_required_text(shop: Shop) -> None:
    """Bản nháp nạp từ site cũ có thể thiếu nội dung."""
    req = make_repair_request(shop.machine, state=State.DRAFT, detail="")
    with pytest.raises(ValidationError, match="Nội dung bất thường"):
        submit(req, by=shop.sender)
    assert state_of(req) == State.DRAFT


def legacy_sample(shop: Shop) -> RepairRequest:
    """Yêu cầu đã sinh ra WO2605151 trên bản thử của site cũ (raw/lab1.json)."""
    start = timezone.make_aware(datetime(2026, 12, 23, 8, 0))
    return make_repair_request(
        shop.machine,
        "ZZTEST Bom rung manh",
        detail="ZZTEST noi dung",
        guidance="ZZTEST huong dan",
        priority=Priority.objects.create(name="Cao", value=1),
        assignee=Employee.objects.create(name="ZZTEST Nhan vien"),
        downtime_from=start,
        downtime_to=start + timedelta(hours=2, minutes=30),
        planned_start=start + timedelta(hours=3),
        planned_end=start + timedelta(hours=27),
    )


@pytest.mark.fr("FR-023")
def test_copy_to_work_order(shop: Shop) -> None:
    req = legacy_sample(shop)
    related = [make_asset("Quạt"), shop.foreign]
    req.related_assets.set(related)
    line = RepairRequestPart.objects.create(
        repair_request=req,
        part=Part.objects.create(name="Vòng bi"),
        quantity=2,
        price=100000,
        uom=Uom.objects.create(name="Cái"),
    )
    order = WorkOrder.objects.get(pk=create_work_order_from(req, by=shop.fixer).pk)

    assert order.status.code == Status.REQUESTED
    assert order.maintenance_type.code == 3
    for name in (
        "name",
        "asset",
        "priority",
        "error_type",
        "assignee",
        "planned_start",
        "planned_end",
        "downtime_from",
        "downtime_to",
    ):
        assert getattr(order, name) == getattr(req, name) is not None, name
    assert (order.overview, order.description) == ("ZZTEST noi dung", "ZZTEST huong dan")
    assert set(order.related_assets.all()) == set(related)
    (part,) = order.parts.all()
    assert (part.part, part.quantity, part.price, part.uom) == (
        line.part,
        Decimal(2),
        Decimal(100000),
        line.uom,
    )
    assert (part.usage, part.actual_quantity) == (WorkOrderPart.Usage.PLANNED, 0)
    # Hai bên thấy nhau.
    req.refresh_from_db()
    assert (order.repair_request, req.work_order, req.state) == (req, order, State.REQUESTED)
    assert ChangeLog.objects.for_object(req).filter(new_value=order.code).exists()
    assert mail.outbox == []


@pytest.mark.fr("FR-023")
@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_double_click_creates_one_work_order(shop: Shop) -> None:
    req = make_repair_request(shop.machine)

    def press() -> None:
        create_work_order_from(req, by=shop.fixer)

    first, second = overlap(press, press)
    assert first is None
    assert isinstance(second, ValidationError)
    assert WorkOrder.objects.filter(repair_request=req).count() == 1
    assert WorkOrder.objects.count() == 1


def order_from(req: RepairRequest, status: int, by: User) -> WorkOrder:
    order = create_work_order_from(req, by=by)
    order.status = type(order.status).objects.get(code=status)
    order.actual_start, order.actual_end = timezone.now(), timezone.now()
    order.save()
    return order


@pytest.fixture
def boss(shop: Shop) -> User:
    return grant_workflow(grant_role(UserFactory.create(), "maintenance_manager"))


@pytest.mark.fr("FR-024")
@pytest.mark.parametrize("leave", ["back_to_progress", "to_draft"])
def test_close_syncs_and_reopen_reverts(shop: Shop, boss: User, leave: str) -> None:
    req = make_repair_request(shop.machine)
    order = order_from(req, Status.WAITING_CLOSE, boss)
    order = apply(order, "close", by=boss)
    assert state_of(req) == State.CLOSED
    if leave == "to_draft":
        order = apply(order, "bypass", by=boss)
        assert state_of(req) == State.CLOSED
    order = apply(order, leave, by=boss)
    assert state_of(req) == State.REQUESTED
    states = ChangeLog.objects.for_object(req).filter(field="state").order_by("pk")
    assert [str(row.new_value) for row in states] == [
        State.REQUESTED.label,
        State.CLOSED.label,
        State.REQUESTED.label,
    ]


@pytest.mark.fr("FR-024")
def test_bypass_closes_request(shop: Shop, boss: User) -> None:
    req = make_repair_request(shop.machine)
    other = make_repair_request(shop.machine, state=State.REQUESTED)
    apply(create_work_order_from(req, by=boss), "bypass", by=boss)
    assert state_of(req) == State.CLOSED
    assert state_of(other) == State.REQUESTED


def test_asset_with_requests_cannot_be_deleted(shop: Shop, admin: User) -> None:
    spare = make_asset("Quạt dự phòng", Asset.objects.get_parent(shop.machine))
    make_repair_request(shop.machine).related_assets.add(spare)
    for asset in (shop.machine, spare):
        with pytest.raises(ValidationError, match="yêu cầu sửa chữa"):
            delete_asset(asset, by=admin)


@pytest.mark.fr("FR-001")
def test_log_hides_names_of_the_old_site(shop: Shop, admin: User) -> None:
    req = make_repair_request(shop.machine)
    ChangeLog.objects.create(
        target=req, field="asset", label="Tài sản", old_value="KHU-MAT / Máy", changed_by=admin
    )
    relocate(
        shop.machine,
        target=Asset.objects.get_parent(shop.foreign),
        location_code=None,
        moved_at=timezone.now(),
        responsible=None,
        reason="",
        by=admin,
    )
    outsider = grant_role(UserFactory.create(), "guest")
    shop.site_b.users.add(outsider)
    rows = list(ChangeLog.objects.for_object(req).filter(field="asset"))
    RepairRequest.objects.get(pk=req.pk).redact_log(rows, outsider)
    assert rows[0].old_value == "(thuộc Site khác)"


@pytest.mark.fr("FR-001")
def test_mail_skips_people_who_lost_sight_of_the_asset(shop: Shop) -> None:
    Employee.objects.filter(pk=shop.worker.pk).update(work_email="truc@example.com")
    shop.worker.refresh_from_db()
    req = make_repair_request(shop.machine, detected_by=shop.worker)
    moved = make_repair_request(shop.foreign, detected_by=shop.worker)
    assert (recipients(req), recipients(moved)) == (["truc@example.com"], [])


@pytest.mark.fr("FR-072")
def test_mail_only_when_turned_on(shop: Shop, django_capture_on_commit_callbacks: Any) -> None:
    people = [
        Employee.objects.create(name=name, work_email=email, active=active)
        for name, email, active in (
            ("A", "a@example.com", True),
            ("B", "b@example.com", True),
            ("Đã nghỉ", "nghi@example.com", False),
            ("Thiếu email", "", True),
        )
    ]
    req = make_repair_request(
        shop.machine, "Bơm\nrung", state=State.DRAFT, detected_by=people[0], assignee=people[1]
    )
    req.email_recipients.set(people)
    assert recipients(req) == ["a@example.com", "b@example.com"]
    with django_capture_on_commit_callbacks(execute=True):
        submit(req, by=shop.sender)
    assert mail.outbox == []
    GeneralSetting.objects.create(pk=GeneralSetting.ONLY_ID, send_mail=True)
    with django_capture_on_commit_callbacks(execute=True):
        cancel(req, by=shop.fixer)
    (message,) = mail.outbox
    assert message.to == ["a@example.com", "b@example.com"]
    assert message.subject == "[Yêu cầu sửa chữa] Đã huỷ: Bơm rung"
