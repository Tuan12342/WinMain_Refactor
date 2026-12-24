"""Ba danh sách đọc từ dòng con của phiếu. Bấm một dòng thì mở phiếu của nó."""

from __future__ import annotations

from typing import Any

from django.db.models import Q

from apps.core.lists.definition import Column, GroupBy, ListDefinition, Preset, register_list

from .models import DowntimeHistory, WorkOrder, WorkOrderPart, WorkOrderTask
from .side_filters import DowntimeFilterSet, PartAnalysisFilterSet, TaskAnalysisFilterSet

ORDER_DATES = {
    "work_order__planned_start": "Bắt đầu dự kiến",
    "work_order__planned_end": "Kết thúc dự kiến",
    "work_order__actual_start": "Bắt đầu thực tế",
    "work_order__actual_end": "Kết thúc thực tế",
}
ORDER_COLUMNS = (
    Column("work_order.code", "Mã phiếu", "work_order__code"),
    Column("work_order.name", "Tên phiếu", "work_order__name"),
    Column("work_order.status", "Trạng thái", "work_order__status__code", "badge"),
    Column("work_order.asset.name", "Tài sản", "work_order__asset__name"),
    Column("work_order.maintenance_type", "Loại bảo trì", "work_order__maintenance_type__code"),
)
ORDER_GROUPS = (
    GroupBy("assignee", "Người giải quyết", "assignee"),
    GroupBy("order_name", "Tên phiếu", "work_order__name"),
    GroupBy("code", "Mã phiếu", "work_order__code"),
    GroupBy("asset", "Tài sản", "work_order__asset"),
    GroupBy("status", "Trạng thái", "work_order__status"),
    GroupBy("maintenance_type", "Loại bảo trì", "work_order__maintenance_type"),
)
ORDER_RELATED = (
    "work_order__status",
    "work_order__asset",
    "work_order__maintenance_type",
    "assignee",
)
SHARED: dict[str, Any] = {
    "permission_model": WorkOrder,
    "detail_url": "workorders:detail",
    "detail_pk": "work_order_id",
}


def usage_labels(values: list[Any]) -> dict[Any, str]:
    return {key: str(label) for key, label in WorkOrderPart.Usage.choices if key in values}


register_list(
    ListDefinition(
        key="work-order-tasks",
        model=WorkOrderTask,
        title="Phân tích công việc nhân viên",
        noun="công việc",
        columns=(
            Column("task", "Công việc", "task__name"),
            Column("description", "Mô tả"),
            Column("assignee", "Người giải quyết", "assignee__name"),
            Column("estimate_hours", "Dự kiến (giờ)", "estimate_hours", "money"),
            Column("actual_hours", "Thực tế (giờ)", "actual_hours", "money"),
            Column("hours_difference", "Chênh lệch (giờ)", kind="money"),
            *ORDER_COLUMNS,
            *(
                Column(path.replace("__", "."), label, path, "datetime")
                for path, label in ORDER_DATES.items()
            ),
        ),
        filterset=TaskAnalysisFilterSet,
        search=("task__name", "work_order__code", "work_order__name"),
        group_bys=ORDER_GROUPS,
        date_fields=ORDER_DATES,
        totals={
            "estimate_hours": "Dự kiến (giờ)",
            "actual_hours": "Thực tế (giờ)",
            "hours_difference": "Chênh lệch (giờ)",
        },
        annotate=lambda items: items.with_difference(),
        select_related=("task", *ORDER_RELATED),
        row_template="workorders/task_row.html",
        **SHARED,
    )
)

register_list(
    ListDefinition(
        key="work-order-parts",
        model=WorkOrderPart,
        title="Phân tích vật tư",
        noun="dòng vật tư",
        columns=(
            Column("part", "Vật tư", "part__name"),
            Column("installed_at", "Ngày lắp đặt", "installed_at", "datetime"),
            Column("price", "Giá", "price", "money"),
            Column("quantity", "SL", "quantity", "money"),
            Column("actual_quantity", "SL thực tế", "actual_quantity", "money"),
            Column("uom", "ĐVT", "uom__name"),
            Column("planned_total", "Chi phí dự kiến", kind="money"),
            Column("actual_total", "Chi phí thực tế", kind="money"),
            Column("usage_label", "Tình trạng vật tư", "usage"),
            Column("assignee", "Người giải quyết", "assignee__name"),
            Column("partner_name", "Đối tác", "partner_name"),
            *ORDER_COLUMNS,
        ),
        filterset=PartAnalysisFilterSet,
        search=("part__name", "part__code", "work_order__code", "work_order__name"),
        group_bys=(
            GroupBy("part", "Vật tư", "part"),
            GroupBy("usage", "Tình trạng vật tư", "usage", labels=usage_labels),
            GroupBy("partner", "Đối tác", "partner_name"),
            GroupBy("installed_month", "Tháng lắp đặt", "installed_at", kind="month"),
            *ORDER_GROUPS,
        ),
        presets={
            "periodic": Preset("Định kỳ", lambda user: Q(work_order__maintenance_type__code=1)),
            "sudden": Preset("Đột xuất", lambda user: Q(work_order__maintenance_type__code=3)),
            "planned": Preset("Trong kế hoạch", lambda user: Q(usage=WorkOrderPart.Usage.PLANNED)),
            "used": Preset("Đã sử dụng", lambda user: Q(usage=WorkOrderPart.Usage.USED)),
        },
        date_fields={"installed_at": "Ngày lắp đặt", **ORDER_DATES},
        totals={"planned_total": "Chi phí dự kiến", "actual_total": "Chi phí thực tế"},
        annotate=lambda items: items.with_totals(),
        select_related=("part", "uom", *ORDER_RELATED),
        row_template="workorders/part_row.html",
        chart_group="installed_month",
        chart_title="Chi phí vật tư thực tế theo tháng lắp đặt",
        chart_total="actual_total",
        **SHARED,
    )
)

register_list(
    ListDefinition(
        key="downtime",
        model=DowntimeHistory,
        title="Lịch sử dừng máy",
        noun="lần dừng máy",
        columns=(
            Column("work_order.asset.name", "Tài sản", "work_order__asset__name"),
            Column("work_order.asset.code", "Mã tài sản", "work_order__asset__code"),
            Column("work_order.code", "Mã phiếu", "work_order__code"),
            Column("work_order.name", "Tên phiếu", "work_order__name"),
            Column("downtime_from", "Từ", "downtime_from", "datetime"),
            Column("downtime_to", "Đến", "downtime_to", "datetime"),
            Column("repair_time", "Thời gian sửa (giờ)", "repair_time", "money"),
            Column("downtime_hours", "Thời gian dừng (giờ)", kind="money"),
            Column("cause", "Nguyên nhân"),
            Column("solution", "Cách khắc phục"),
            Column("assignee", "Người giải quyết", "assignee__name"),
            Column("work_order.error_type", "Loại lỗi", "work_order__error_type__name"),
            Column("void_label", "Hiệu lực"),
        ),
        filterset=DowntimeFilterSet,
        search=("work_order__asset__name", "work_order__asset__code", "work_order__code"),
        group_bys=(
            GroupBy("month", "Tháng", "downtime_from", kind="month"),
            GroupBy("asset", "Tài sản", "work_order__asset"),
            GroupBy("cause", "Nguyên nhân", "cause"),
        ),
        date_fields={"downtime_from": "Ngày bắt đầu dừng"},
        totals={"downtime_hours": "Thời gian dừng (giờ)", "repair_time": "Thời gian sửa (giờ)"},
        annotate=lambda items: items.with_hours(),
        select_related=("work_order__asset", "work_order__error_type", "assignee"),
        default_sort="-downtime_from",
        row_template="workorders/downtime_row.html",
        chart_group="asset",
        chart_title="Thời gian dừng theo tài sản",
        chart_total="downtime_hours",
        **SHARED,
    )
)
