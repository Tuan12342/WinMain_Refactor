"""Phiếu tồn từ web cũ (KB-12) và "Chờ tôi duyệt" theo tên người nghiệm thu."""

from __future__ import annotations

from importlib import import_module
from typing import Any

import pytest
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.db import connection
from django.test import Client

from apps.core.models import ChangeLog
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import Status
from apps.workorders.tones import due_note, tone
from apps.workorders.transitions import apply
from tests.factories import UserFactory, make_work_order
from tests.reports.helpers import period, sheet_rows, table_of

from .conftest import LIST_URL, Plant, names, noon

pytestmark = pytest.mark.django_db
LABEL = "Tồn từ web cũ"


def make_backlog(plant: Plant, name: str = "Tồn", status: int = Status.OPEN, **more: Any) -> Any:
    fields = {"planned_start": noon(-9), "planned_end": noon(-8), "assignee": plant.employee}
    order = make_work_order(plant.machine, name, status, **fields | more)
    WorkOrder.objects.filter(pk=order.pk).update(is_backlog=True, legacy_id=order.pk)
    order.refresh_from_db()
    return order


def counts(client: Client, query: str = "") -> dict[str, int]:
    page = client.get(f"{LIST_URL}?view=list&{query}")
    return {link.label: link.count for link in page.context["quick_tabs"]}


def test_backlog_leaves_working_lists(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    before = counts(client)
    make_backlog(plant)
    make_backlog(plant, "Tồn chờ đóng", Status.WAITING_CLOSE, approver=plant.manager)
    after = counts(client)
    for label in ("Của tôi", "Chưa hoàn thành", "Quá hạn", "Chờ tôi duyệt"):
        assert after[label] == before[label], label
    assert (before[LABEL], after[LABEL]) == (0, 2)
    assert after["Tất cả"] == before["Tất cả"] + 2
    # Tìm kiếm và bộ lọc thường vẫn ra phiếu tồn.
    assert "Tồn" in names(plant.manager, "q=tồn")
    assert "Tồn" in names(plant.manager, f"status={plant.orders[0].status_id}")


def test_report_still_lists_backlog(client: Client, plant: Plant) -> None:
    order = make_backlog(plant)
    client.force_login(plant.manager)
    rows = sheet_rows(client.get("/reports/m3/export/", period(status=order.status_id)))
    assert order.code in {line[0] for line in table_of(rows, "Mã CV")[1]}


@pytest.mark.parametrize("due", [noon(-8), None])
def test_backlog_is_named_but_not_red(client: Client, plant: Plant, due: Any) -> None:
    order = make_backlog(plant, planned_end=due)
    note, found = due_note(order), tone(order)
    assert note is not None and found is not None
    assert (note.text, note.is_late) == (LABEL, False)
    assert (found.css, found.label) == ("tone-backlog", LABEL)
    client.force_login(plant.manager)
    row = client.get(f"{LIST_URL}?view=list&preset=backlog").content.decode().split("<tbody>")[1]
    assert "tone-overdue" not in row
    # Một lần ở khối cho màn hình hẹp, một lần ở cột Hạn; badge cạnh trạng thái không lặp lại.
    assert row.split("</tbody>")[0].count(LABEL) == 2
    detail = client.get(f"/work-orders/{order.pk}/").content.decode()
    assert f'tone-backlog-badge">{LABEL}' in detail
    assert "due-late" not in detail


def test_any_transition_returns_order(plant: Plant) -> None:
    order = make_backlog(plant)
    moved = apply(order, "start", by=plant.manager)
    order.refresh_from_db()
    assert not moved.is_backlog
    assert not order.is_backlog
    assert order.name in names(plant.manager, "preset=overdue")
    assert order.name not in names(plant.manager, "preset=backlog")


def test_closed_backlog_is_not_listed(client: Client, plant: Plant) -> None:
    order = make_backlog(plant)
    apply(order, "bypass", by=plant.manager)
    client.force_login(plant.manager)
    assert counts(client)[LABEL] == 0


def test_finished_order_is_never_called_backlog(client: Client, plant: Plant) -> None:
    """Bản mã trước đóng phiếu mà không xoá dấu; lên lại bản mới thì phiếu đó không phải tồn."""
    order = make_backlog(plant, status=Status.DONE)
    client.force_login(plant.manager)
    assert counts(client)[LABEL] == 0
    assert (tone(order), due_note(order)) == (None, None)


def test_awaiting_me_is_personal(client: Client, plant: Plant) -> None:
    other = UserFactory.create()
    for name, approver in (("Của tôi", plant.manager), ("Của người khác", other), ("Trống", None)):
        make_work_order(plant.machine, name, Status.CHECKED, approver=approver)
    assert names(plant.manager, "preset=awaiting_me") == {"Của tôi", "Trống"}
    everyone = {"Của tôi", "Của người khác", "Trống"}
    assert names(plant.manager, "preset=awaiting_all") == everyone

    client.force_login(plant.manager)
    page = client.get(f"{LIST_URL}?view=list&preset=week&preset=awaiting_me&q=của")
    wider = page.context["wider"]
    assert wider.label == "Xem tất cả phiếu tôi được duyệt"
    assert "preset=week&preset=awaiting_all" in wider.url
    assert "q=c" in wider.url
    assert wider.label in page.content.decode()
    opened = client.get(wider.url)
    assert not any(link.is_current for link in opened.context["quick_tabs"])
    assert "Tất cả phiếu tôi được duyệt" in {chip.label for chip in opened.context["chips"]}
    # Đổi tab thì bỏ bộ lọc rộng hơn, nếu không mọi tab chỉ còn phiếu chờ duyệt.
    make_backlog(plant)
    assert counts(client, "preset=awaiting_all") == counts(client)
    assert all(
        "awaiting_all" not in link.url and "preset=week" in link.url
        for link in opened.context["quick_tabs"]
    )
    assert client.get(f"{LIST_URL}?view=list&preset=overdue").context["wider"] is None


def test_mark_legacy_backlog(plant: Plant) -> None:
    kind = ContentType.objects.get_for_model(WorkOrder)
    made = {
        name: make_work_order(plant.machine, name, status)
        for name, status in (
            ("cũ mở", Status.OPEN),
            ("cũ đóng", Status.DONE),
            ("cũ mở, đã làm lại", Status.OPEN),
            ("cũ mở, chỉ sửa ưu tiên", Status.OPEN),
            ("mới mở", Status.OPEN),
        )
    }
    for number, (name, order) in enumerate(made.items(), 1):
        if name != "mới mở":
            WorkOrder.objects.filter(pk=order.pk).update(legacy_id=number)
    log = {"content_type": kind, "field": "status", "label": "Trạng thái"}
    # Nhật ký chép từ web cũ không tính là đã có người xử lý lại.
    ChangeLog.objects.create(**log, object_id=made["cũ mở"].pk, legacy_id=1)
    ChangeLog.objects.create(**log, object_id=made["cũ mở, đã làm lại"].pk)
    ChangeLog.objects.create(
        content_type=kind,
        object_id=made["cũ mở, chỉ sửa ưu tiên"].pk,
        field="priority",
        label="Độ ưu tiên",
    )
    before = dict(WorkOrder.objects.values_list("pk", "updated_at"))

    migration = import_module("apps.workorders.migrations.0008_mark_legacy_backlog")
    migration.mark(apps, None)
    assert set(WorkOrder.objects.filter(is_backlog=True)) == {
        made["cũ mở"],
        made["cũ mở, chỉ sửa ưu tiên"],
    }
    assert dict(WorkOrder.objects.values_list("pk", "updated_at")) == before


def test_previous_release_can_still_add_orders(plant: Plant) -> None:
    """Mã cũ không biết cột này nên câu INSERT của nó không có cột; DB phải tự điền."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT column_default, is_nullable FROM information_schema.columns "
            "WHERE table_name = %s AND column_name = 'is_backlog'",
            [WorkOrder._meta.db_table],
        )
        assert cursor.fetchone() == ("false", "NO")
