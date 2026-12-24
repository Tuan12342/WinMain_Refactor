"""Ba loại dòng con của phiếu: công việc, vật tư, chi phí khác. Cả ba dùng chung một bộ view."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from apps.core.lists.definition import Column

from .field_locks import is_locked
from .line_forms import CostLineForm, LineForm, PartLineForm, TaskLineForm
from .models import WorkOrder


@dataclass(frozen=True)
class LineSection:
    key: str
    """Vừa là tên quan hệ trên phiếu, vừa là tên trong bảng khoá trường, vừa nằm trên URL."""
    title: str
    noun: str
    form_class: type[LineForm]
    columns: tuple[Column, ...]
    rows: Callable[[Any], Any]
    """Nhận quan hệ dòng con, trả queryset đủ cột để hiện."""
    source: str = ""
    """Ô chọn danh mục; chọn xong thì điền sẵn các ô trong `fills`."""
    fills: tuple[str, ...] = ()
    has_totals: bool = False


SECTIONS = {
    section.key: section
    for section in (
        LineSection(
            "tasks",
            "Công việc chi tiết",
            "công việc",
            TaskLineForm,
            (
                Column("task", "Công việc"),
                Column("description", "Mô tả"),
                Column("method", "Phương thức"),
                Column("expected_results", "Kết quả mong đợi"),
                Column("assignee", "Người giải quyết"),
                Column("estimate_hours", "Dự kiến (giờ)", kind="money"),
                Column("actual_hours", "Thực tế (giờ)", kind="money"),
                Column("done_label", "Tình trạng"),
            ),
            lambda lines: lines.select_related("task", "assignee"),
            "task",
            ("description", "method", "expected_results", "estimate_hours"),
        ),
        LineSection(
            "parts",
            "Vật tư",
            "vật tư",
            PartLineForm,
            (
                Column("part", "Vật tư"),
                Column("quantity", "SL", kind="money"),
                Column("actual_quantity", "SL thực tế", kind="money"),
                Column("uom", "ĐVT"),
                Column("price", "Giá", kind="money"),
                Column("planned_total", "Chi phí dự kiến", kind="money"),
                Column("actual_total", "Chi phí thực tế", kind="money"),
                Column("installed_at", "Ngày lắp đặt", kind="datetime"),
                Column("assignee", "Người giải quyết"),
                Column("partner_name", "Đối tác"),
                Column("description", "Mô tả"),
                Column("usage_label", "Tình trạng"),
            ),
            lambda lines: lines.with_totals().select_related("part", "uom", "assignee"),
            "part",
            ("description", "uom", "price"),
            has_totals=True,
        ),
        LineSection(
            "costs",
            "Chi phí khác",
            "chi phí",
            CostLineForm,
            (
                Column("name", "Tên"),
                Column("cost_type", "Loại chi phí"),
                Column("estimated_quantity", "SL dự kiến", kind="money"),
                Column("estimated_price", "Đơn giá dự kiến", kind="money"),
                Column("planned_total", "Chi phí dự kiến", kind="money"),
                Column("actual_quantity", "SL thực tế", kind="money"),
                Column("actual_price", "Đơn giá thực tế", kind="money"),
                Column("actual_total", "Chi phí thực tế", kind="money"),
                Column("description", "Mô tả"),
            ),
            lambda lines: lines.with_totals().select_related("cost_type"),
            has_totals=True,
        ),
    )
}


@dataclass
class LinePanel:
    """Một bảng dòng con sẵn sàng để hiện."""

    section: LineSection
    order: WorkOrder
    can_edit: bool
    form: Any = None
    """Form đang mở; None là không dòng nào đang sửa."""
    problem: str = ""

    def __post_init__(self) -> None:
        self.items = list(self.section.rows(getattr(self.order, self.section.key)))
        self.editing = self.form.instance.pk if self.form else None

    @property
    def focus_id(self) -> str:
        """Ô nhận con trỏ sau khi bảng được thay, để người dùng bàn phím không bị lạc."""
        if self.form is None:
            return f"{self.section.key}_add"
        name = next(iter(self.form.errors), "") or getattr(self.form, "focus", "")
        if name not in self.form.fields:
            name = next(iter(self.form.fields))
        return str(self.form[name].id_for_label)

    @property
    def rows(self) -> list[tuple[Any, list[tuple[Column, Any]]]]:
        return [
            (item, [(column, column.value(item)) for column in self.section.columns])
            for item in self.items
        ]

    @property
    def is_adding(self) -> bool:
        return self.form is not None and self.editing is None

    @property
    def width(self) -> int:
        return len(self.section.columns) + 1

    @property
    def totals(self) -> dict[str, Decimal]:
        return {
            "planned": sum((item.planned_total for item in self.items), Decimal(0)),
            "actual": sum((item.actual_total for item in self.items), Decimal(0)),
        }


def make_panel(order: WorkOrder, key: str, user: Any, **options: Any) -> LinePanel:
    can_edit = user.has_perm("workorders.change_workorder") and not is_locked(
        key, order.status.code
    )
    return LinePanel(SECTIONS[key], order, can_edit, **options)
