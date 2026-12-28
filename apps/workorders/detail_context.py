"""Dữ liệu cho trang form phiếu."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from apps.core.lists.definition import find_list
from apps.core.models import GeneralSetting
from apps.core.stale import original_values
from apps.planning.models import MaintenancePlan
from apps.repair_requests.models import RepairRequest

from .durations import duration_text
from .lines import make_panel
from .models import WorkOrder
from .notifications import mail_problem
from .printing import may_print
from .progress import steps_of
from .removal import may_delete
from .task_groups import TaskGroupForm
from .tones import due_note
from .transitions import available

# Tên tab trên URL → nhãn và các ô nhập nằm trong tab. Ô nào có trên form cũng phải kể ở đây,
# nếu không ô sai nằm trong tab ẩn mà trang không tự mở tab đó.
TABS: dict[str, tuple[str, tuple[str, ...]]] = {
    "general": (
        "Tổng quát",
        (
            "name",
            "asset",
            "related_assets",
            "progress",
            "image",
            "clear_image",
            "assignee",
            "approver",
            "supplier",
            "project",
            "maintenance_type",
            "priority",
            "error_type",
            "error_level",
            "work_order_type",
            "downtime_type",
            "overview",
            "description",
            "planned_start",
            "planned_end",
            "actual_start",
            "actual_end",
            "records_downtime",
            "records_breakdown_analysis",
            "downtime_from",
            "downtime_to",
            "repair_time",
        ),
    ),
    "completion": ("Hoàn thành", ("completion_notes", "problem", "cause", "solution")),
    "tasks": ("Công việc", ()),
    "parts": ("Vật tư", ()),
    "costs": ("Chi phí khác", ()),
    "meters": ("Thông số", ("meter_when_done",)),
    "email": ("Email", ("email_recipients",)),
}


def detail_queryset(user: Any) -> QuerySet[WorkOrder]:
    return (
        WorkOrder.objects.visible_to(user)
        .with_costs()
        .select_related(
            "status",
            "asset__importance",
            "asset__location_code",
            "asset__managing_department",
            "assignee",
            "approver",
            "supplier",
            "project",
            "maintenance_type",
            "priority",
            "error_type",
            "error_level",
            "work_order_type",
            "downtime_type",
            "created_by",
            "time_rule",
            "meter_rule",
            "event_rule",
        )
    )


def source_request(order: WorkOrder, user: Any) -> RepairRequest | None:
    """Yêu cầu sinh ra phiếu. Tài sản của nó có thể đã sang Site người này không thấy."""
    if order.repair_request_id is None or not user.has_perm("repair_requests.view_repairrequest"):
        return None
    return RepairRequest.objects.visible_to(user).filter(pk=order.repair_request_id).first()


def source_plan(order: WorkOrder, user: Any) -> MaintenancePlan | None:
    """Kế hoạch sinh ra phiếu, nếu người này xem được nó."""
    if order.plan_id is None or not user.has_perm("planning.view_maintenanceplan"):
        return None
    return MaintenancePlan.objects.visible_to(user).filter(pk=order.plan_id).first()


def detail_context(
    order: WorkOrder, form: Any, user: Any, tab: str, problems: list[str]
) -> dict[str, Any]:
    definition = find_list("work-orders")
    assert definition is not None  # noqa: S101 (lỗi khai báo, không phải dữ liệu vào)
    wrong = set(form.errors) if form is not None and form.is_bound else set()
    tabs = [
        {"key": key, "label": label, "has_error": bool(wrong & set(fields))}
        for key, (label, fields) in TABS.items()
    ]
    # Có ô sai thì mở tab chứa ô sai đầu tiên, trừ khi tab đang mở cũng có ô sai.
    in_error = [item["key"] for item in tabs if item["has_error"]]
    if in_error and tab not in in_error:
        tab = str(in_error[0])
    actions = available(order, user)
    unit = GeneralSetting.current().unit_of_time
    return {
        "object": order,
        "order": order,
        "form": form,
        "problems": [*problems, *(form.non_field_errors() if form is not None and wrong else [])],
        "version": form.version if form is not None else order.updated_at.isoformat(),
        "original": original_values(form),
        "shown": ",".join(form.fields) if form is not None else "",
        "tabs": tabs,
        "active_tab": tab if tab in TABS else "general",
        "tone": definition.tone(order),
        "steps": steps_of(order.status.code),
        "due_note": due_note(order),
        "actions": {
            place: [item for item in actions if item.placement == place]
            for place in ("main", "side", "more")
        },
        "source_request": source_request(order, user),
        "source_plan": source_plan(order, user),
        "source_rule": order.time_rule or order.meter_rule or order.event_rule,
        "can_delete": may_delete(order, user),
        "can_print": may_print(order),
        "related_assets": order.related_assets.all().visible_to(user),  # type: ignore[attr-defined]
        "panels": {key: make_panel(order, key, user) for key in ("tasks", "parts", "costs")},
        "group_form": TaskGroupForm.for_order(order, user),
        "planned_duration": duration_text(order.planned_start, order.planned_end, unit),
        "actual_duration": duration_text(order.actual_start, order.actual_end, unit),
        "downtime_duration": duration_text(order.downtime_from, order.downtime_to, unit),
        "mail_problem": mail_problem(),
        "can_notify": user.has_perm("workorders.change_workorder") and order.progress < 100,
    }
