"""Bảng cũ nào thành bảng mới nào. Lệnh nạp và lệnh đối chiếu cùng dùng."""

from __future__ import annotations

from typing import Any

from apps.assets import models as assets
from apps.catalogs import models as catalogs

from .table_base import Table
from .tables_asset import ASSET, ASSET_LINES, METERS, SITES
from .tables_catalog import CATALOGS, PARTS, PEOPLE
from .tables_order import WORK
from .tables_plan import PLANS

__all__ = ["ASSET", "BY_NAME", "PEOPLE", "TABLES", "TARGETS", "Table"]

TABLES = [
    *CATALOGS, *PEOPLE, *PARTS, ASSET, *SITES, *ASSET_LINES, *METERS, *PLANS, *WORK,
]  # fmt: skip
"""Theo thứ tự nạp: bảng được trỏ tới đứng trước."""
TARGETS: dict[str, Any] = {table.legacy: table.target for table in TABLES} | {
    "cmms.work.order.status": catalogs.WorkOrderStatus,
    "cmms.maintenance.type": catalogs.MaintenanceType,
    "cmms.asset.category": assets.AssetCategory,
}
BY_NAME: dict[str, Table] = {table.legacy: table for table in TABLES}
