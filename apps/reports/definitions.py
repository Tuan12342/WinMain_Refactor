"""Các báo cáo dạng bảng: form lọc, cách lấy dòng, cột. Đối chiếu từng cột với mẫu gốc nằm ở
`plans/261223-0939-workflow-init/reports/report-field-checklist.md`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.db.models import QuerySet, Sum

from apps.core.lists.definition import Column

from .forms import AllOrdersForm, FinishedForm, LifetimeForm, ReportForm, UnfinishedForm
from .rows import Data, lifetime_left_out, lifetime_rows, orders_by, orders_without

VIEW_ORDERS = "workorders.view_workorder"


@dataclass(frozen=True)
class Report:
    key: str
    title: str
    noun: str
    form_class: type[ReportForm]
    columns: tuple[Column, ...]
    rows: Callable[[Any, Data], QuerySet[Any]]
    left_out: Callable[[Any, Data], str]
    """Câu nói có bao nhiêu dòng bị bỏ vì thiếu ngày; rỗng khi không có."""
    detail_url: str
    number: str = ""
    """Ký hiệu biểu mẫu."""
    issue: str = ""
    """Lần ban hành."""
    totals: tuple[str, ...] = ()
    """Cột được cộng ở dòng cuối."""
    signatures: tuple[str, ...] = ()
    numbered: bool = False
    """Có cột STT."""
    national: bool = False
    """In quốc hiệu và ngày báo cáo."""
    permissions: tuple[str, ...] = (VIEW_ORDERS,)

    def allows(self, user: Any) -> bool:
        return bool(user.has_perms(self.permissions))

    def sums(self, items: QuerySet[Any]) -> dict[str, Any]:
        if not self.totals:
            return {}
        found = items.order_by().aggregate(**{f"sum_{name}": Sum(name) for name in self.totals})
        return {name: found[f"sum_{name}"] or 0 for name in self.totals}


CODE = Column("code", "Mã CV")
NAME = Column("name", "Tên Công Việc")
OVERVIEW = Column("overview", "Nội Dung Công Việc")
ASSET = Column("asset.name", "Tài Sản")
PLACE = Column("asset.parent_name", "Vị Trí Lắp Đặt")
STATUS = Column("status", "Trạng Thái", kind="badge")
KIND = Column("maintenance_type", "Loại Công Việc")
DUE = Column("planned_end", "Ngày Tới Hạn", kind="date")
HOURS = Column("planned_hours", "Số Giờ Ước Tính", kind="number")
WORKER = Column("assignee.name", "Người Thực Hiện")
APPROVER = Column("approver.display_name", "Người Phê Duyệt")
COSTS = (
    Column("estimated_cost", "Chi Phí Ước Tính", kind="money"),
    Column("actual_cost", "Chi Phí Thực Tế", kind="money"),
)
COST_TOTALS = ("estimated_cost", "actual_cost")
NO_START = orders_without("planned_start", "ngày bắt đầu dự kiến")

REPORTS = {
    report.key: report
    for report in (
        Report(
            key="m3",
            title="Danh sách công việc chưa hoàn thành",
            noun="phiếu",
            number="M3",
            issue="1",
            form_class=UnfinishedForm,
            rows=orders_by("planned_start"),
            left_out=NO_START,
            detail_url="workorders:detail",
            columns=(
                *(CODE, NAME, OVERVIEW, ASSET, PLACE, STATUS, DUE, KIND, HOURS, WORKER),
                *COSTS,
            ),
            totals=COST_TOTALS,
        ),
        Report(
            key="m4",
            title="Danh sách công việc",
            noun="phiếu",
            number="M4",
            issue="01",
            form_class=AllOrdersForm,
            rows=orders_by("planned_start"),
            left_out=NO_START,
            detail_url="workorders:detail",
            columns=(
                CODE,
                NAME,
                OVERVIEW,
                Column("completion_notes", "Ghi chú hoàn thành công việc"),
                ASSET,
                PLACE,
                STATUS,
                KIND,
                Column("priority", "Độ Ưu Tiên"),
                Column("progress", "Tiến Độ (%)", kind="number"),
                Column("planned_start", "Ngày BĐ Dự Kiến", kind="date"),
                Column("planned_end", "Ngày KT Dự Kiến", kind="date"),
                Column("actual_start", "Ngày BĐ Thực Tế", kind="date"),
                Column("actual_end", "Ngày KT Thực Tế", kind="date"),
                Column("assignee.name", "Người Giải Quyết"),
                APPROVER,
                *COSTS,
            ),
            totals=COST_TOTALS,
            signatures=("Duyệt", "Đơn vị sử dụng", "Đơn vị bảo trì", "Người lập"),
        ),
        Report(
            key="m5",
            title="Danh sách công việc đã hoàn thành",
            noun="phiếu",
            number="M5",
            issue="01",
            form_class=FinishedForm,
            rows=orders_by("actual_end"),
            left_out=orders_without("actual_end", "ngày kết thúc thực tế"),
            detail_url="workorders:detail",
            columns=(
                *(CODE, NAME, OVERVIEW, ASSET, PLACE, STATUS, DUE, KIND, HOURS, WORKER, APPROVER),
                *COSTS,
            ),
            totals=COST_TOTALS,
        ),
        Report(
            key="lifetime",
            title="Báo cáo tuổi thọ thiết bị",
            noun="tài sản",
            form_class=LifetimeForm,
            rows=lifetime_rows,
            left_out=lifetime_left_out,
            detail_url="assets:detail",
            columns=(
                Column("name", "Tên thiết bị"),
                Column("code", "Mã"),
                Column("serial", "Serial"),
                Column("origin", "Xuất xứ"),
                Column("category", "Loại"),
                Column("total_cost", "Chi phí", kind="money"),
                Column("supplier", "Nguồn cung cấp"),
                Column("usage_duration", "Đã sử dụng (ngày)", kind="number"),
                Column("life_duration", "Tuổi thọ (ngày)", kind="number"),
                Column("parent_name", "Vị trí lắp đặt"),
            ),
            numbered=True,
            national=True,
            permissions=(VIEW_ORDERS, "assets.view_asset"),
        ),
    )
}
