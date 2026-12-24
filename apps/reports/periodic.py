"""M2: một phiếu định kỳ in chung với các phiếu đột xuất đang mở của cùng tài sản."""

from __future__ import annotations

from collections.abc import Sequence
from typing import IO, Any

from django import forms
from django.db.models import QuerySet
from django.utils import timezone

from apps.assets.fields import ScopedModelMultipleChoiceField
from apps.core.forms import StyledFormMixin
from apps.workorders.models import WorkOrder, WorkOrderPart
from apps.workorders.statuses import unfinished

from .workbook import ReportBook

TITLE = "Phiếu bảo dưỡng định kỳ"
CORRECTIVE = 3
"""Mã loại bảo trì "Đột xuất"."""
SIGNERS = ("Trưởng BP. Bảo trì", "Đơn vị quản lý thiết bị", "Đơn vị thực hiện bảo trì")
TASK_HEAD = (
    "Công việc định kỳ (WO định kỳ)",
    "Nội dung công việc",
    "Thời gian dự kiến (h)",
    "Thời gian thực tế (h)",
    "Người giải quyết",
    "Kết quả",
)
CORRECTIVE_HEAD = (
    "Công việc đột xuất",
    "Nội dung công việc",
    "Mã c. việc",
    "Ngày bđ dự kiến",
    "Người giải quyết",
    "Kết quả",
)
PART_HEAD = ("Vật tư", "WO Code", "SL dự kiến", "SL thực tế", "Đơn vị")


def candidates(visible: QuerySet[WorkOrder], order: WorkOrder) -> QuerySet[WorkOrder]:
    """Phiếu đột xuất của cùng tài sản, chưa hoàn thành và chưa huỷ."""
    return (
        visible.filter(unfinished(), asset=order.asset_id, maintenance_type__code=CORRECTIVE)
        .exclude(pk=order.pk)
        .select_related("status", "assignee")
        .order_by("planned_start", "code")
    )


class PeriodicForm(StyledFormMixin):
    orders = ScopedModelMultipleChoiceField(
        label="Phiếu đột xuất in kèm",
        queryset=WorkOrder.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"invalid_choice": "Có phiếu vừa đóng hoặc không còn thấy được. Chọn lại."},
    )

    def __init__(self, *args: Any, order: WorkOrder, user: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        field: Any = self.fields["orders"]
        field.scope_to(user)
        field.queryset = candidates(field.queryset, order)
        field.label_from_instance = lambda item: f"{item.code} · {item.name} ({item.status})"


def moment(value: Any) -> str:
    return f"{timezone.localtime(value):%d-%m-%Y %H:%M}" if value else ""


def write_periodic(order: WorkOrder, extra: Sequence[WorkOrder]) -> IO[bytes]:
    book = ReportBook("M2", (34, 36, 18, 18, 24, 18))
    book.heading(TITLE, "M2", "01")
    for label, text in (
        ("Tên công việc", order.name),
        ("Mã công việc", order.code),
        ("Tài sản", order.asset.name),
        ("Vị trí lắp đặt", order.asset.parent_name),
        ("Người giải quyết", order.assignee.name if order.assignee else ""),
        ("Ngày bắt đầu dự kiến", moment(order.planned_start)),
        ("Ngày bắt đầu thực tế", moment(order.actual_start)),
        ("Ngày kết thúc thực tế", moment(order.actual_end)),
    ):
        book.line(label, text)
    book.skip()
    book.table_head(TASK_HEAD)
    for line in order.tasks.select_related("task", "assignee"):
        book.table_row(
            [
                (line.task.name, "text"),
                (line.description, "text"),
                (line.estimate_hours, "number"),
                (line.actual_hours, "number"),
                (line.assignee, "text"),
                (None, "text"),
            ]
        )
    book.skip()
    book.table_head(CORRECTIVE_HEAD)
    for item in extra:
        book.table_row(
            [
                (item.name, "text"),
                (item.overview, "text"),
                (item.code, "text"),
                (item.planned_start, "date"),
                (item.assignee, "text"),
                (None, "text"),
            ]
        )
    book.skip()
    book.table_head(PART_HEAD)
    parts = WorkOrderPart.objects.filter(work_order__in=[order, *extra])
    for part in parts.select_related("part", "work_order", "uom").order_by(
        "work_order__code", "pk"
    ):
        book.table_row(
            [
                (part.part.name, "text"),
                (part.work_order.code, "text"),
                (part.quantity, "number"),
                (part.actual_quantity, "number"),
                (part.uom, "text"),
            ]
        )
    book.skip()
    for label in ("Ghi chú: ", "", ""):
        book.merged(0, book.last, label + "." * 200, book.plain)
        book.skip()
    book.signatures(SIGNERS)
    return book.close()
