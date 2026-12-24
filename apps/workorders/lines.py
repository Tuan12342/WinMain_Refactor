"""Ba loại dòng con của phiếu: công việc, vật tư, chi phí khác. Cả ba dùng chung một bộ view."""

from __future__ import annotations

from typing import Any

from django.urls import reverse

from apps.core.lines.section import LinePanel, LineSection
from apps.core.lists.definition import Column

from .field_locks import is_locked
from .line_forms import CostLineForm, PartLineForm, TaskLineForm
from .models import WorkOrder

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


def make_panel(order: WorkOrder, key: str, user: Any, **options: Any) -> LinePanel:
    can_edit = user.has_perm("workorders.change_workorder") and not is_locked(
        key, order.status.code
    )
    url = reverse("workorders:lines", args=[order.pk, key])
    return LinePanel(SECTIONS[key], order, url, can_edit, can_delete=can_edit, **options)
