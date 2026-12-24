from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client

from apps.accounts.models import User
from apps.core.models import ChangeLog
from apps.workorders.models import DowntimeHistory, WorkOrder
from apps.workorders.statuses import Status
from apps.workorders.transition_table import TRANSITIONS
from apps.workorders.transitions import apply, available
from tests.factories import UserFactory, make_work_order

from .conftest import Plant, noon
from .rules import ACTIONS, STATUSES, permission_for

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-032")]
DATES: dict[str, Any] = {"actual_start": noon(-1), "actual_end": noon()}
DOWNTIME: dict[str, Any] = DATES | {
    "records_downtime": True,
    "downtime_from": noon(-1),
    "downtime_to": noon(-1) + timedelta(hours=5),
    "repair_time": Decimal(3),
    "cause": "Hỏng vòng bi",
}


def person_with(plant: Plant, *codenames: str) -> User:
    user = UserFactory.create()
    names = ["view_workorder", "view_asset", *codenames]
    user.user_permissions.add(*Permission.objects.filter(codename__in=names))
    plant.site_a.users.add(user)
    return User.objects.get(pk=user.pk)


def status_of(order: WorkOrder) -> int:
    return WorkOrder.objects.select_related("status").get(pk=order.pk).status.code


def press(client: Client, order: WorkOrder, action: str) -> Any:
    order.refresh_from_db()
    data = {"action": action, "version": order.updated_at.isoformat()}
    return client.post(f"/work-orders/{order.pk}/", data)


def test_table_has_exactly_the_documented_actions() -> None:
    assert set(TRANSITIONS) == set(ACTIONS)


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("source", STATUSES)
def test_transition_matrix(client: Client, plant: Plant, source: int, action: str) -> None:
    """Mọi cặp trạng thái và hành động: đủ quyền, chỉ thiếu đúng quyền đó, sai trạng thái."""
    sources, target, _ = ACTIONS[action]
    needed = permission_for(action, source)
    others = {permission_for(a, s) for a in ACTIONS for s in STATUSES} - {needed}
    order = make_work_order(plant.machine, status=source, **DATES)
    allowed, denied = person_with(plant, needed), person_with(plant, *others)
    if source not in sources:
        assert action not in {item.key for item in available(order, allowed)}
        with pytest.raises(ValidationError, match="không thực hiện được"):
            apply(order, action, by=allowed)
        assert status_of(order) == source
        return
    client.force_login(denied)
    assert action not in {item.key for item in available(order, denied)}
    assert press(client, order, action).status_code == 403
    assert status_of(order) == source
    client.force_login(allowed)
    assert action in {item.key for item in available(order, allowed)}
    assert press(client, order, action).status_code == 302
    assert status_of(order) == target


def test_one_action_at_most_between_two_statuses() -> None:
    pairs = [(source, target) for sources, target, _ in ACTIONS.values() for source in sources]
    assert len(pairs) == len(set(pairs))


@pytest.mark.parametrize("action", ["request_close", "close", "close_history"])
@pytest.mark.parametrize("missing", ["actual_start", "actual_end"])
def test_request_close_requires_actual_dates(plant: Plant, action: str, missing: str) -> None:
    source = ACTIONS[action][0][0]
    order = make_work_order(plant.machine, status=source, **(DATES | {missing: None}))
    with pytest.raises(ValidationError, match="thực tế"):
        apply(order, action, by=plant.manager)
    assert status_of(order) == source


def test_stale_copy_cannot_repeat_a_transition(plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.CHECKED)
    apply(order, "open", by=plant.manager)
    with pytest.raises(ValidationError, match="Mở"):
        apply(order, "open", by=plant.manager)


@pytest.mark.fr("FR-036")
@pytest.mark.parametrize("leave", ["back_to_progress", "reopen", "to_draft", "bypass"])
def test_close_sets_and_leaving_resets_progress(plant: Plant, leave: str) -> None:
    order = make_work_order(plant.machine, status=Status.WAITING_CLOSE, **DOWNTIME)
    closed = apply(order, "close", by=plant.manager)
    assert closed.progress == 100
    row = DowntimeHistory.objects.get(work_order=order)
    assert (row.is_void, row.cause, row.repair_time) == (False, "Hỏng vòng bi", 3)
    left = apply(order, leave, by=plant.manager)
    row.refresh_from_db()
    assert row.is_void
    assert left.progress == (100 if leave == "bypass" else 0)


@pytest.mark.fr("FR-036")
def test_close_reopen_close_single_downtime_row(plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.WAITING_CLOSE, **DOWNTIME)
    apply(order, "close", by=plant.manager)
    first = DowntimeHistory.objects.get(work_order=order)
    apply(order, "back_to_progress", by=plant.manager)
    WorkOrder.objects.filter(pk=order.pk).update(cause="Thiếu dầu")
    apply(order, "request_close", by=plant.manager)
    apply(order, "close", by=plant.manager)
    again = DowntimeHistory.objects.get(work_order=order)
    assert (again.pk, again.is_void, again.cause) == (first.pk, False, "Thiếu dầu")


@pytest.mark.fr("FR-036")
@pytest.mark.parametrize("missing", ["downtime_from", "downtime_to", "repair_time"])
def test_close_needs_downtime_fields_only_when_linked(plant: Plant, missing: str) -> None:
    fields = DOWNTIME | {missing: None}
    order = make_work_order(plant.machine, status=Status.WAITING_CLOSE, **fields)
    with pytest.raises(ValidationError, match="dừng máy"):
        apply(order, "close", by=plant.manager)
    WorkOrder.objects.filter(pk=order.pk).update(records_downtime=False)
    apply(order, "close", by=plant.manager)
    assert not DowntimeHistory.objects.exists()


@pytest.mark.fr("FR-071")
def test_transition_is_logged_with_its_author(plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.WAITING_CLOSE, **DATES)
    apply(order, "close", by=plant.manager)
    logs = ChangeLog.objects.for_object(order)
    assert {log.field for log in logs} == {"status", "progress"}
    assert {log.changed_by for log in logs} == {plant.manager}


def test_unknown_action_and_missing_permission(plant: Plant) -> None:
    order = make_work_order(plant.machine, status=Status.CHECKED)
    with pytest.raises(ValidationError):
        apply(order, "khong_co", by=plant.manager)
    with pytest.raises(PermissionDenied):
        apply(order, "open", by=person_with(plant))
