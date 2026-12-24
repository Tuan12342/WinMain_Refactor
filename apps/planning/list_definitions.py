from __future__ import annotations

from typing import Any

from django.db.models import Q

from apps.core.chatter.registry import register_chatter
from apps.core.lists.definition import Column, GroupBy, ListDefinition, Preset, register_list
from apps.core.lists.lookups import Lookup, register_lookup

from .filters import GenerationLogFilterSet, PlanFilterSet
from .log_models import MAX_ATTEMPTS
from .models import GenerationLog, MaintenancePlan

Kind, Result = GenerationLog.Kind, GenerationLog.Result


def labels_from(choices: Any) -> Any:
    return lambda values: {value: str(label) for value, label in choices if value in values}


register_list(
    ListDefinition(
        key="maintenance-plans",
        model=MaintenancePlan,
        title="Kế hoạch bảo trì",
        noun="kế hoạch",
        columns=(
            Column("name", "Tên", "name"),
            Column("code", "Mã", "code"),
            Column("asset.name", "Tài sản", "asset__name"),
            Column("project", "Dự án", "project__name"),
            Column("work_order_type", "Loại WO", "work_order_type__name"),
            Column("priority", "Độ ưu tiên", "priority__value"),
            Column("created_at", "Ngày tạo", "created_at", "datetime"),
            Column("approved_label", "Phê duyệt", "approved"),
        ),
        filterset=PlanFilterSet,
        search=("name", "code", "asset__name", "asset__code", "project__name"),
        group_bys=(
            GroupBy("code", "Mã", "code"),
            GroupBy("asset", "Tài sản", "asset"),
            GroupBy("work_order_type", "Loại WO", "work_order_type"),
            GroupBy("project", "Dự án", "project"),
            GroupBy("month", "Tháng tạo", "created_at", kind="month"),
            GroupBy("approver", "Người nghiệm thu", "approver"),
            GroupBy("assignee", "Người giải quyết", "assignee"),
            GroupBy("priority", "Độ ưu tiên", "priority"),
        ),
        presets={
            "waiting": Preset("Chờ duyệt", lambda user: Q(approved=False)),
            "approved": Preset("Đã duyệt", lambda user: Q(approved=True)),
        },
        date_fields={"created_at": "Ngày tạo"},
        select_related=("asset", "project", "work_order_type", "priority"),
        default_sort="name",
        detail_url="planning:detail",
        create_url_name="planning:create",
        row_template="planning/row.html",
        chart_group="month",
        chart_title="Số kế hoạch theo tháng tạo",
    )
)

register_list(
    ListDefinition(
        key="generation-logs",
        model=GenerationLog,
        title="Nhật ký sinh phiếu",
        noun="dòng nhật ký",
        columns=(
            Column("rule_name", "Luật", "rule_name"),
            Column("updated_at", "Lần cuối", "updated_at", "datetime"),
            Column("kind_label", "Loại luật", "kind"),
            Column("plan.name", "Kế hoạch", "plan__name"),
            Column("result_label", "Kết quả", "result"),
            Column("work_order.code", "Phiếu", "work_order__code"),
            Column("reason", "Lý do"),
            Column("attempts", "Số lần thử", "attempts", "number"),
        ),
        filterset=GenerationLogFilterSet,
        search=("rule_name", "plan__name", "plan__code", "work_order__code", "reason"),
        group_bys=(
            GroupBy("plan", "Kế hoạch", "plan"),
            GroupBy("result", "Kết quả", "result", labels=labels_from(Result.choices)),
            GroupBy("kind", "Loại luật", "kind", labels=labels_from(Kind.choices)),
            GroupBy("day", "Ngày", "updated_at", kind="day"),
        ),
        presets={
            "failed": Preset("Đang lỗi", lambda user: Q(result="failed")),
            "exhausted": Preset(
                "Lỗi hết lượt thử",
                lambda user: Q(result="failed", attempts__gte=MAX_ATTEMPTS),
            ),
        },
        date_fields={"updated_at": "Lần cuối"},
        select_related=("plan", "work_order"),
        default_sort="-updated_at",
        detail_url="planning:log",
        row_template="planning/log_row.html",
    )
)

register_lookup(
    Lookup(
        "maintenance-plans",
        "planning.view_maintenanceplan",
        lambda user: MaintenancePlan.objects.visible_to(user).order_by("name", "pk"),
        ("name", "code", "asset__name"),
    )
)

register_chatter(MaintenancePlan)
