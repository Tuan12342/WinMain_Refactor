"""Kế hoạch và luật sinh phiếu."""

from __future__ import annotations

from apps.planning import models as planning

from .columns import (
    Choice,
    Column,
    Flag,
    Link,
    Links,
    Moment,
    Number,
    Override,
    Text,
)
from .table_base import NAME, PART, Table

CONTENT: dict[str, Column] = {
    "assignee": Link("assign_to", "hr.employee"),
    "approver": Link("assign_to_approve", "res.users"),
    "work_order_type": Link("work_order_type", "cmms.work.order.type"),
    "priority": Link("priority", "cmms.priority"),
    "project": Link("project_id", "cmms.project"),
    "error_type": Link("error_type_id", "cmms.error.type"),
    "completion_days": Override("estimate_completion_days"),
    "overview": Text("overview"),
    "description": Text("description"),
}
CONTENT_LINKS = {
    "tasks": Links("task_ids", "cmms.task"),
    "task_groups": Links("task_group_ids", "cmms.task.group"),
}
RULE = NAME | CONTENT | {"plan": Link("schedule_id", "cmms.scheduled.maintenance", required=True)}

PLANS = [
    Table(
        "cmms.scheduled.maintenance",
        planning.MaintenancePlan,
        NAME
        | CONTENT
        | {
            "code": Text("code"),
            "asset": Link("main_asset_id", "cmms.asset", required=True),
            "admin_note": Text("admin_note"),
            "approved": Flag("is_activated"),
        },
        CONTENT_LINKS
        | {
            "related_assets": Links("asset_ids", "cmms.asset"),
            "email_recipients": Links("notification_ids", "hr.employee"),
        },
    ),
    Table(
        "cmms.schedule.part.line",
        planning.PlanPart,
        PART | {"plan": Link("schedule_id", "cmms.scheduled.maintenance", required=True)},
    ),
    Table(
        "cmms.schedule.trigger",
        planning.TimeRule,
        RULE
        | {
            "asset": Link("asset_id", "cmms.asset"),
            "generate_open": Flag("generate_wo_with_open_status"),
            "anchor_at": Moment("start_on", required=True),
            "is_floating": Flag("floating_schedule"),
        },
        CONTENT_LINKS,
        derived=(
            "active",
            "frequency",
            "unit",
            "periods_ahead",
            "end_at",
            "next_due",
            "last_scheduled_for",
        ),
    ),
    Table(
        "cmms.schedule.meter.reading",
        planning.MeterRule,
        RULE
        | {
            "generate_open": Flag("generate_wo_with_open_status"),
            "compare": Choice("compare_meter_reading", {"reading_is_less_than": "lt"}, "gt"),
            "threshold": Number("mile_stone", 3),
            "frequency": Number("frequency", 3),
            "start_at": Number("start_at", 3),
            "alarm_diff": Number("meter_alarm_diff", 3, 0),
            "is_floating": Flag("floating_schedule"),
        },
        CONTENT_LINKS,
        derived=("active", "meter", "mode", "end_value", "next_value", "counted_from"),
    ),
    Table(
        "cmms.schedule.event",
        planning.EventRule,
        RULE
        | {
            "asset": Link("asset_id", "cmms.asset", required=True),
            "event_type": Link("event_type", "cmms.event.type", required=True),
            "active": Flag("is_activated_for_event"),
        },
        CONTENT_LINKS,
    ),
    Table(
        "cmms.trigger.day.part.line",
        planning.RulePart,
        PART | {"time_rule": Link("trigger_id", "cmms.schedule.trigger", required=True)},
    ),
    Table(
        "cmms.trigger.meter.part.line",
        planning.RulePart,
        PART | {"meter_rule": Link("trigger_id", "cmms.schedule.meter.reading", required=True)},
        offset=10**9,
    ),
    Table(
        "cmms.trigger.event.part.line",
        planning.RulePart,
        PART | {"event_rule": Link("trigger_id", "cmms.schedule.event", required=True)},
        offset=2 * 10**9,
    ),
]
