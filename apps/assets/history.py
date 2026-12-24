"""Tab Lịch sử: chỉ đọc. Yêu cầu sửa chữa và kế hoạch được thêm ở phase 6, 8."""

from __future__ import annotations

from typing import Any

from apps.workorders.models import WorkOrder, WorkOrderPart
from apps.workorders.statuses import FINISHED

from .costs import with_total_cost
from .models import Asset, LocationHistory

MAX_ROWS = 50
"""Mỗi bảng hiện chừng này dòng mới nhất; xem đủ thì mở danh sách tương ứng."""


def history_context(asset: Asset, user: Any) -> dict[str, Any]:
    moves = (
        LocationHistory.objects.visible_to(user)
        .filter(asset=asset)
        .select_related("from_code", "to_code", "responsible")
    )
    context: dict[str, Any] = {"asset": asset, "max_rows": MAX_ROWS, "moves": first(moves)}
    if not user.has_perm("workorders.view_workorder"):
        return context
    orders = (
        WorkOrder.objects.visible_to(user)
        .filter(asset=asset)
        .select_related("status", "maintenance_type")
        .order_by("-pk")
    )
    parts = (
        WorkOrderPart.objects.visible_to(user)
        .filter(work_order__asset=asset)
        .with_totals()
        .select_related("part", "uom", "work_order")
        .order_by("-pk")
    )
    done = {"work_order__status__code__in": FINISHED}
    return context | {
        "shows_orders": True,
        "used_parts": first(parts.filter(**done)),
        "planned_parts": first(parts.exclude(**done)),
        "open_orders": first(orders.exclude(status__code__in=FINISHED)),
        "closed_orders": first(orders.filter(status__code__in=FINISHED).with_costs()),
        "total_cost": with_total_cost(Asset.objects.filter(pk=asset.pk)).get().total_cost,
    }


def first(items: Any) -> dict[str, Any]:
    """Các dòng mới nhất và tổng số dòng."""
    return {"rows": list(items[:MAX_ROWS]), "count": items.count()}
