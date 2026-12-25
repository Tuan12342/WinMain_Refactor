"""Danh mục, người, vật tư."""

from __future__ import annotations

from apps.accounts.models import Department, Employee, Job
from apps.assets import models as assets
from apps.catalogs import models as catalogs

from .columns import (
    Flag,
    Link,
    Links,
    Number,
    Text,
)
from .table_base import CODED, DESCRIBED, NAME, PART, Table

CATALOGS = [
    Table("cmms.priority", catalogs.Priority, NAME | {"value": Number("value", 0, 0)}),
    Table("cmms.error.type", catalogs.ErrorType, CODED),
    Table("cmms.error.level", catalogs.ErrorLevel, DESCRIBED),
    Table("cmms.downtime.type", catalogs.DowntimeType, NAME),
    Table("cmms.work.order.type", catalogs.WorkOrderType, NAME),
    Table("cmms.misc.cost.type", catalogs.MiscCostType, CODED),
    Table("cmms.event.type", catalogs.EventType, NAME | {"code": Text("code")}),
    Table("cmms.phase.arising", catalogs.PhaseArising, DESCRIBED),
    Table("product.uom", catalogs.Uom, NAME | {"active": Flag("active")}),
    Table(
        "res.partner",
        catalogs.Partner,
        NAME | {"code": Text("ref"), "active": Flag("active")},
    ),
    Table("cmms.asset.status", assets.AssetStatus, DESCRIBED),
    Table("cmms.asset.important.level", assets.ImportanceLevel, DESCRIBED),
    Table("cmms.asset.location.code", assets.LocationCode, NAME | {"code": Text("code")}),
]
PEOPLE = [
    Table(
        "hr.department",
        Department,
        NAME,
        late={
            "parent": Link("parent_id", "hr.department"),
            "manager": Link("manager_id", "hr.employee"),
        },
    ),
    Table("hr.job", Job, NAME),
    Table(
        "hr.employee",
        Employee,
        NAME
        | {
            "code": Text("code"),
            "department": Link("department_id", "hr.department"),
            "job": Link("job_id", "hr.job"),
            "work_email": Text("work_email"),
            "work_phone": Text("work_phone"),
            "mobile": Text("mobile_phone"),
            "active": Flag("active"),
        },
        late={"manager": Link("parent_id", "hr.employee")},
        derived=("user",),
    ),
]
PARTS = [
    Table(
        "product.product",
        catalogs.Part,
        DESCRIBED
        | {
            "code": Text("default_code"),
            "price": Number("standard_price", 2, 0),
            "uom": Link("uom_id", "product.uom"),
            "active": Flag("active"),
        },
    ),
    Table("cmms.bom", catalogs.Bom, NAME),
    Table(
        "cmms.bom.part.line",
        catalogs.BomLine,
        PART | {"bom": Link("bom_id", "cmms.bom", required=True)},
    ),
    Table(
        "cmms.task",
        catalogs.Task,
        DESCRIBED
        | {
            "method": Text("method"),
            "expected_results": Text("expected_results"),
            "estimate_hours": Number("estimate_hours", 2, 0),
        },
    ),
    Table("cmms.task.group", catalogs.TaskGroup, NAME, {"tasks": Links("task_ids", "cmms.task")}),
]
