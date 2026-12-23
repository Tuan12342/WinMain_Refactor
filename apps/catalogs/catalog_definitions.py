from __future__ import annotations

from apps.core.crud.definition import CatalogDefinition, register

from . import models

MAINTENANCE = "Bảo trì"
MATERIALS = "Vật tư và đối tác"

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
)
