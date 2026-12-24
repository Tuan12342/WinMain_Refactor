"""Lập phiếu từ kế hoạch và luật."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from django.core.exceptions import ValidationError

from apps.catalogs.models import MaintenanceType, Task
from apps.core.models import Attachment
from apps.workorders.models import WorkOrder, WorkOrderPart, WorkOrderTask
from apps.workorders.services import check_project, create_work_order
from apps.workorders.statuses import Status

from .models import MaintenancePlan
from .rule_models import Rule

PERIODIC = 1
"""`MaintenanceType.code` của loại Định kỳ."""
COPIED = (
    "assignee",
    "approver",
    "work_order_type",
    "priority",
    "error_type",
    "overview",
    "description",
)


def effective(plan: MaintenancePlan, rule: Rule, name: str) -> Any:
    """Giá trị của luật; luật để trống thì lấy của kế hoạch. Số 0 không phải là trống."""
    value = getattr(rule, name)
    return getattr(plan, name) if value is None or value == "" else value


def effective_list(plan: MaintenancePlan, rule: Rule, name: str) -> Any:
    own = getattr(rule, name)
    return own if own.exists() else getattr(plan, name)


def usable_project(plan: MaintenancePlan, rule: Rule) -> Any:
    """Dự án của phiếu. Tài sản đã sang Site khác thì bỏ dự án, phiếu bảo trì vẫn phải ra."""
    project = effective(plan, rule, "project")
    try:
        check_project(project, rule.target)
    except ValidationError:
        return None
    return project


def build_work_order(
    plan: MaintenancePlan, rule: Rule, *, scheduled_for: datetime, **source: Any
) -> WorkOrder:
    """`scheduled_for` là ngày bắt đầu dự kiến. `source`: các cột ghi nguồn sinh ra phiếu."""
    days = effective(plan, rule, "completion_days") or 0
    order = create_work_order(
        asset=rule.target,
        name=rule.name,
        status=Status.OPEN if rule.generate_open else Status.DRAFT,
        by=None,
        maintenance_type=MaintenanceType.objects.get(code=PERIODIC),
        project=usable_project(plan, rule),
        planned_start=scheduled_for,
        planned_end=scheduled_for + timedelta(days=days),
        generated_open=rule.generate_open,
        plan=plan,
        scheduled_for=scheduled_for if rule.kind == "time" else None,
        **{f"{rule.kind}_rule": rule},
        **{name: effective(plan, rule, name) for name in COPIED},
        **source,
    )
    order.related_assets.set(plan.related_assets.all())
    order.email_recipients.set(plan.email_recipients.all())
    _add_tasks(order, plan, rule)
    _add_parts(order, plan, rule)
    _add_files(order, plan)
    return order


def _add_tasks(order: WorkOrder, plan: MaintenancePlan, rule: Rule) -> None:
    """Công việc chọn riêng cùng công việc của các nhóm, mỗi việc một dòng."""
    groups = effective_list(plan, rule, "task_groups").all()
    order.task_groups.set(groups)
    chosen = effective_list(plan, rule, "tasks").values("pk")
    grouped = Task.objects.filter(groups__in=groups).values("pk")
    tasks = Task.objects.filter(pk__in=chosen.order_by().union(grouped.order_by()), active=True)
    WorkOrderTask.objects.bulk_create(
        WorkOrderTask(
            work_order=order,
            task=task,
            description=task.description,
            method=task.method,
            expected_results=task.expected_results,
            estimate_hours=task.estimate_hours,
        )
        for task in tasks
    )


def _add_parts(order: WorkOrder, plan: MaintenancePlan, rule: Rule) -> None:
    lines: Any = effective_list(plan, rule, "parts")
    WorkOrderPart.objects.bulk_create(
        WorkOrderPart(
            work_order=order,
            part_id=line.part_id,
            quantity=line.quantity,
            price=line.price,
            uom_id=line.uom_id,
            usage=WorkOrderPart.Usage.PLANNED,
        )
        for line in lines.all()
    )


def _add_files(order: WorkOrder, plan: MaintenancePlan) -> None:
    """Dùng chung file trên đĩa: luật hằng tuần mà chép file thì ổ đĩa đầy dần.

    `delete_chatter` chỉ xoá file khi không còn bản ghi nào trỏ tới.
    """
    Attachment.objects.bulk_create(
        Attachment(
            target=order,
            file=item.file.name,
            name=item.name,
            size=item.size,
            uploaded_by_id=item.uploaded_by_id,
            uploaded_at=item.uploaded_at,
        )
        for item in Attachment.objects.for_object(plan).order_by("pk")
    )
