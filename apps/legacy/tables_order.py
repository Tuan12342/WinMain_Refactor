"""Sự kiện, yêu cầu sửa chữa, phiếu công việc."""

from __future__ import annotations

from apps.assets import models as assets
from apps.repair_requests.models import RepairRequest, RepairRequestPart
from apps.workorders import models as orders

from .columns import (
    Choice,
    Flag,
    Link,
    Links,
    Moment,
    Number,
    Text,
)
from .table_base import DESCRIBED, NAME, PART, Table

WORK = [
    Table(
        "cmms.asset.event",
        assets.AssetEvent,
        {
            "asset": Link("asset_id", "cmms.asset", required=True),
            "event_type": Link("name", "cmms.event.type", required=True),
            "occurred_at": Moment("date_submitted", required=True),
            "description": Text("description"),
        },
    ),
    Table(
        "cmms.unusual.breakdown",
        RepairRequest,
        NAME
        | {
            "code": Text("code"),
            "asset": Link("main_asset_id", "cmms.asset", required=True),
            "state": Text("state"),
            "arising_at": Moment("arising_date", required=True),
            "detected_by": Link("person_detect", "hr.employee", required=True),
            "error_type": Link("error_type_id", "cmms.error.type", required=True),
            "priority": Link("priority", "cmms.priority"),
            "detail": Text("unusual_breakdown_detail"),
            "downtime_from": Moment("downtime_from"),
            "assignee": Link("assign_to", "hr.employee"),
            "planned_start": Moment("time_to_check"),
            "planned_end": Moment("time_to_check_end"),
            "guidance": Text("test_case"),
            "treatment_notes": Text("assistant_comments"),
        },
        {
            "related_assets": Links("asset_ids", "cmms.asset"),
            "email_recipients": Links("notification", "hr.employee"),
        },
        derived=("downtime_to",),
    ),
    Table(
        "cmms.wor.part.line",
        RepairRequestPart,
        PART | {"repair_request": Link("work_request_id", "cmms.unusual.breakdown", required=True)},
    ),
    Table(
        "cmms.work.order",
        orders.WorkOrder,
        NAME
        | {
            "asset": Link("main_asset_id", "cmms.asset", required=True),
            "status": Link("work_order_status", "cmms.work.order.status", required=True),
            "maintenance_type": Link("maintenance_type", "cmms.maintenance.type"),
            "priority": Link("priority", "cmms.priority"),
            "error_type": Link("error_type_id", "cmms.error.type"),
            "error_level": Link("error_level", "cmms.error.level"),
            "work_order_type": Link("work_order_type_id", "cmms.work.order.type"),
            "downtime_type": Link("downtime_type_id", "cmms.downtime.type"),
            "project": Link("project_id", "cmms.project"),
            "assignee": Link("assign_to", "hr.employee"),
            "approver": Link("assign_to_approve", "res.users"),
            "supplier": Link("supplier", "res.partner"),
            "overview": Text("overview"),
            "description": Text("description"),
            "planned_start": Moment("sugested_start_date"),
            "planned_end": Moment("suggest_end_date"),
            "actual_start": Moment("date_start"),
            "records_downtime": Flag("generate_downtime_history"),
            "records_breakdown_analysis": Flag("generate_breakdown_analysis"),
            "downtime_from": Moment("downtime_from"),
            "repair_time": Number("repair_time"),
            "completion_notes": Text("completion_notes"),
            "problem": Text("problem_details"),
            "cause": Text("root_issue"),
            "solution": Text("solution_for_problem"),
            "meter_at_generation": Number("meter_ref", 3),
            "meter_when_done": Number("meter_when_repair", 3),
            "meter_frequency": Number("meter_frequence", 3),
            "plan": Link("schedule_id", "cmms.scheduled.maintenance"),
            "meter_rule": Link("schedule_meter_reading_trigger", "cmms.schedule.meter.reading"),
            "event_rule": Link("schedule_event_id", "cmms.schedule.event"),
            "generated_open": Flag("rule_generate_wo_with_open_status"),
        },
        {
            "related_assets": Links("asset_ids", "cmms.asset"),
            "task_groups": Links("task_group_ids", "cmms.task.group"),
            "email_recipients": Links("notification_ids", "hr.employee"),
        },
        derived=(
            "code",
            "progress",
            "repair_request",
            "actual_end",
            "downtime_to",
            "time_rule",
            "scheduled_for",
            "source_meter",
            "source_event",
            "is_backlog",
        ),
    ),
    Table(
        "cmms.task.line",
        orders.WorkOrderTask,
        {
            "work_order": Link("work_order_id", "cmms.work.order", required=True),
            "task": Link("name", "cmms.task", required=True),
            "description": Text("description"),
            "method": Text("method"),
            "expected_results": Text("expected_results"),
            "assignee": Link("assign_to", "hr.employee"),
            "estimate_hours": Number("estimate_hours"),
            "actual_hours": Number("actual_hours"),
            "done": Flag("status"),
        },
    ),
    Table(
        "cmms.wo.part.line",
        orders.WorkOrderPart,
        PART
        | {
            "work_order": Link("work_order_id", "cmms.work.order", required=True),
            "actual_quantity": Number("actual_quantity", 3, 0),
            "installed_at": Moment("commit_date"),
            "assignee": Link("assign_to", "hr.employee"),
            "partner_name": Text("partner"),
            "description": Text("description"),
            "usage": Choice("is_used", {"is_used": "is_used"}, "is_planning"),
        },
    ),
    Table(
        "cmms.work.order.misc.cost",
        orders.WorkOrderCost,
        DESCRIBED
        | {
            "work_order": Link("work_order_id", "cmms.work.order", required=True),
            "cost_type": Link("type", "cmms.misc.cost.type"),
            "estimated_quantity": Number("est_quantity", 3, 0),
            "estimated_price": Number("est_price", 2, 0),
            "actual_quantity": Number("actual_quantity", 3, 0),
            "actual_price": Number("actual_price", 2, 0),
        },
    ),
    Table(
        "cmms.downtime.history",
        orders.DowntimeHistory,
        {
            "work_order": Link("wo_id", "cmms.work.order", required=True),
            "repair_time": Number("time_to_repair"),
            "cause": Text("downtime_reason"),
            "solution": Text("resolve_solution"),
            "assignee": Link("user_resolve", "hr.employee"),
        },
        derived=("downtime_from", "downtime_to"),
    ),
]
