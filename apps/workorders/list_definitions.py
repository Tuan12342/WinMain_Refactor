from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.db.models import Q
from django.db.models.functions import Length, Substr

from apps.assets.models import Asset
from apps.core.chatter.registry import register_chatter
from apps.core.dashboard import DefaultTile, register_default_tile
from apps.core.imports.spec import ImportSpec, register_import
from apps.core.lists.dates import current_period, day_start
from apps.core.lists.definition import (
    CalendarSource,
    Column,
    GroupBy,
    GroupKind,
    ListDefinition,
    Preset,
    register_list,
)
from apps.core.lists.lookups import Lookup, register_lookup
from apps.core.lists.table import CellNote, QuickTab

from . import side_lists  # noqa: F401 (import để đăng ký ba danh sách phụ)
from .board import card_extra, reachable_columns
from .filters import WorkOrderFilterSet, people_on_orders
from .forms import WorkOrderDraftForm
from .models import WorkOrder
from .statuses import Status, finished, overdue, start_of_today, unfinished
from .tones import due_note, tone


def planned_in(kind: GroupKind) -> Q:
    start, end = current_period(kind)
    return Q(planned_start__gte=start, planned_start__lt=end)


def planned_today() -> Q:
    today = start_of_today()
    return Q(planned_start__gte=today, planned_start__lt=day_start((today + timedelta(1)).date()))


# Trạng thái chờ duyệt → quyền của người duyệt.
APPROVALS = {Status.CHECKED: "accounts.wo_open", Status.WAITING_CLOSE: "accounts.wo_close"}


def approves(user: Any) -> list[int]:
    return [status for status, permission in APPROVALS.items() if user.has_perm(permission)]


def awaiting(user: Any) -> Q:
    return Q(status__code__in=approves(user))


PRESETS = {
    "mine": Preset("Của tôi", lambda user: Q(assignee__user=user.pk)),
    "unfinished": Preset("Chưa hoàn thành", lambda user: unfinished()),
    "finished": Preset("Đã hoàn thành", lambda user: finished()),
    "overdue": Preset("Quá hạn", lambda user: overdue()),
    "awaiting_me": Preset("Chờ tôi duyệt", lambda user: awaiting(user)),
    # Bảy bộ lọc của site cũ: bốn theo ngày bắt đầu dự kiến, ba theo loại luật đã sinh ra phiếu.
    "today": Preset("Công việc hàng ngày", lambda user: planned_today()),
    "week": Preset("Công việc trong tuần", lambda user: planned_in("week")),
    "month": Preset("Công việc trong tháng", lambda user: planned_in("month"), "start_month"),
    "year": Preset("Công việc trong năm", lambda user: planned_in("year"), "start_month"),
    "by_time": Preset(
        "Sinh theo luật thời gian", lambda user: Q(time_rule__isnull=False), "time_rule"
    ),
    "by_meter": Preset(
        "Sinh theo luật thông số", lambda user: Q(meter_rule__isnull=False), "meter_rule"
    ),
    "by_event": Preset(
        "Sinh theo luật sự kiện", lambda user: Q(event_rule__isnull=False), "event_rule"
    ),
}


def parent_labels(paths: list[Any]) -> dict[Any, str]:
    return {asset.path: str(asset) for asset in Asset.objects.filter(path__in=paths)}


# Đủ 19 kiểu nhóm của site cũ, thêm ba kiểu theo luật đi kèm ba bộ lọc sẵn theo luật.
GROUP_BYS = (
    GroupBy("assignee", "Người thực hiện", "assignee"),
    GroupBy("approver", "Người nghiệm thu", "approver"),
    GroupBy("priority", "Độ ưu tiên", "priority"),
    GroupBy("status", "Tình trạng", "status"),
    GroupBy("maintenance_type", "Loại bảo trì", "maintenance_type"),
    GroupBy("project", "Dự án", "project"),
    GroupBy("error_type", "Loại lỗi/mảng bảo trì", "error_type"),
    GroupBy("error_level", "Mức độ lỗi", "error_level"),
    GroupBy("start_month", "Tháng", "planned_start", kind="month"),
    GroupBy("asset_name", "Tài sản", "asset__name"),
    GroupBy("asset", "Tài sản (có đường dẫn)", "asset"),
    GroupBy(
        "asset_parent",
        "Tài sản cha",
        "parent_path",
        expression=Substr("asset__path", 1, Length("asset__path") - Asset.steplen),
        labels=parent_labels,
    ),
    GroupBy("asset_location", "Mã vị trí chi tiết", "asset__location_code"),
    GroupBy("asset_department", "Bộ phận quản lý/sử dụng", "asset__managing_department"),
    GroupBy("asset_category", "Nhóm tài sản", "asset__category"),
    GroupBy("downtime_type", "Loại ngừng máy", "downtime_type"),
    GroupBy("work_order_type", "Loại WO", "work_order_type"),
    GroupBy("supplier", "Nhà cung cấp", "supplier"),
    GroupBy("asset_partner", "Đối tác của tài sản", "asset__partner"),
    GroupBy("time_rule", "Luật thời gian", "time_rule"),
    GroupBy("meter_rule", "Luật thông số", "meter_rule"),
    GroupBy("event_rule", "Luật sự kiện", "event_rule"),
)


register_list(
    ListDefinition(
        key="work-orders",
        model=WorkOrder,
        title="Phiếu công việc",
        noun="phiếu",
        columns=(
            Column("code", "Mã", "code"),
            Column("name", "Tên", "name"),
            Column("status", "Trạng thái", "status__code", "badge"),
            Column("asset.name", "Tài sản", "asset__name"),
            Column("asset.code", "Mã tài sản", "asset__code"),
            Column("assignee", "Người giải quyết", "assignee__name"),
            Column("priority", "Độ ưu tiên", "priority__value"),
            Column("maintenance_type", "Loại bảo trì", "maintenance_type__code"),
            Column("planned_start", "Bắt đầu dự kiến", "planned_start", "datetime"),
            Column("planned_end", "Kết thúc dự kiến", "planned_end", "datetime"),
            Column("actual_start", "Bắt đầu thực tế", "actual_start", "datetime"),
            Column("actual_end", "Kết thúc thực tế", "actual_end", "datetime"),
            Column("project", "Dự án", "project__name"),
            Column("estimated_cost", "Chi phí dự kiến", kind="money"),
            Column("actual_cost", "Chi phí thực tế", kind="money"),
        ),
        table_columns=(
            Column("code", "Mã", "code"),
            Column(
                "name",
                "Tên phiếu, tài sản",
                "name",
                second=lambda order: CellNote(order.asset.full_name),
            ),
            Column("status", "Trạng thái", "status__code", "badge"),
            Column("assignee", "Người giải quyết", "assignee__name", empty="Chưa giao"),
            Column("planned_end", "Hạn", "planned_end", "date", second=due_note),
            Column("priority", "Ưu tiên", "priority__value"),
        ),
        quick_tabs={
            "mine": QuickTab("Của tôi"),
            "unfinished": QuickTab("Chưa hoàn thành"),
            "finished": QuickTab("Đã hoàn thành"),
            "overdue": QuickTab("Quá hạn", is_alert=True),
            "awaiting_me": QuickTab("Chờ tôi duyệt", offered=lambda user: bool(approves(user))),
            "today": QuickTab("Theo ngày"),
        },
        inline_filters=("status", "assignee"),
        filterset=WorkOrderFilterSet,
        search=("code", "name", "asset__code", "asset__name"),
        group_bys=GROUP_BYS,
        presets=PRESETS,
        date_fields={
            "planned_start": "Bắt đầu dự kiến",
            "planned_end": "Kết thúc dự kiến",
            "actual_start": "Bắt đầu thực tế",
            "actual_end": "Kết thúc thực tế",
        },
        totals={"estimated_cost": "Chi phí dự kiến", "actual_cost": "Chi phí thực tế"},
        annotate=lambda items: items.with_costs(),
        select_related=(
            "status",
            "asset",
            "assignee",
            "priority",
            "maintenance_type",
            "project",
        ),
        default_sort="-code",
        detail_url="workorders:detail",
        create_url_name="workorders:create",
        card_extra=card_extra,
        kanban_targets=reachable_columns,
        tone=tone,
        kanban_group="status",
        card_template="workorders/card.html",
        row_template="workorders/row.html",
        calendar=CalendarSource("planned_start", "planned_end"),
        chart_group="start_month",
        chart_title="Số phiếu theo tháng bắt đầu dự kiến",
    )
)

register_default_tile(
    DefaultTile(
        "Việc của tôi",
        "work-orders",
        {"preset": ["mine", "unfinished"], "sort": ["planned_end"]},
    ),
    DefaultTile("Quá hạn", "work-orders", {"preset": ["overdue"], "sort": ["planned_end"]}),
    DefaultTile(
        "Chờ tôi duyệt",
        "work-orders",
        {"preset": ["awaiting_me"], "sort": ["planned_end"]},
        lambda user: bool(approves(user)),
    ),
)

register_chatter(WorkOrder)

register_lookup(
    Lookup(
        "users",
        "workorders.view_workorder",
        people_on_orders,
        ("username", "last_name", "first_name"),
    )
)

register_import(
    ImportSpec(
        key="work-orders",
        title="phiếu nháp",
        permission="workorders.add_workorder",
        form_class=WorkOrderDraftForm,
        back_url_name="core:list",
        back_url_key="work-orders",
        note="Mỗi dòng thành một phiếu nháp, mã do hệ thống cấp. "
        "Ở cột Tài sản, ghi mã hoặc tên đầy đủ (Cha / Con).",
    )
)
