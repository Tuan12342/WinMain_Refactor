from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from apps.core.crud.definition import CatalogDefinition, delete_object, register
from apps.core.lines.section import LineSection
from apps.core.lists.definition import Column

from . import models
from .line_forms import BomLineForm

MAINTENANCE = "Bảo trì"
MATERIALS = "Vật tư và đối tác"


def delete_bom(bom: Any) -> None:
    if bom.assets.exists():
        raise ValidationError("BOM đang gán cho tài sản. Bỏ đánh dấu “Đang dùng” thay vì xoá.")
    delete_object(bom)


register(
    CatalogDefinition(
        "work-order-statuses",
        models.WorkOrderStatus,
        MAINTENANCE,
        ("code", "name"),
        (),
        search=("name",),
    ),
    CatalogDefinition(
        "maintenance-types",
        models.MaintenanceType,
        MAINTENANCE,
        ("code", "name"),
        (),
        search=("name",),
    ),
    CatalogDefinition(
        "priorities",
        models.Priority,
        MAINTENANCE,
        ("name", "value", "active"),
        ("name", "value", "description", "active"),
        search=("name",),
    ),
    CatalogDefinition("error-types", models.ErrorType, MAINTENANCE),
    CatalogDefinition("error-levels", models.ErrorLevel, MAINTENANCE),
    CatalogDefinition("downtime-types", models.DowntimeType, MAINTENANCE),
    CatalogDefinition("work-order-types", models.WorkOrderType, MAINTENANCE),
    CatalogDefinition("misc-cost-types", models.MiscCostType, MAINTENANCE),
    CatalogDefinition("event-types", models.EventType, MAINTENANCE),
    CatalogDefinition("phases-arising", models.PhaseArising, MAINTENANCE),
    CatalogDefinition(
        "tasks",
        models.Task,
        MAINTENANCE,
        ("name", "method", "estimate_hours", "active"),
        ("name", "method", "description", "expected_results", "estimate_hours", "active"),
        search=("name", "method"),
    ),
    CatalogDefinition(
        "task-groups",
        models.TaskGroup,
        MAINTENANCE,
        ("name", "description", "active"),
        ("name", "description", "tasks", "active"),
        search=("name",),
    ),
    CatalogDefinition("uoms", models.Uom, MATERIALS),
    CatalogDefinition("partners", models.Partner, MATERIALS),
    CatalogDefinition(
        "parts",
        models.Part,
        MATERIALS,
        ("code", "name", "uom", "price", "active"),
        ("code", "name", "uom", "price", "description", "active"),
        select_related=("uom",),
    ),
    CatalogDefinition(
        "boms",
        models.Bom,
        MATERIALS,
        ("name", "description", "active"),
        ("name", "description", "active"),
        search=("name",),
        delete=delete_bom,
        sections=(
            LineSection(
                "lines",
                "Vật tư của BOM",
                "vật tư",
                BomLineForm,
                (
                    Column("part", "Tên vật tư"),
                    Column("price", "Giá", kind="money"),
                    Column("quantity", "SL dự kiến", kind="money"),
                    Column("uom", "ĐVT"),
                ),
                lambda lines: lines.select_related("part", "uom"),
                "part",
                ("price", "uom"),
            ),
        ),
    ),
)
