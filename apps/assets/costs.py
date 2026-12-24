from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db.models import F, OuterRef, QuerySet, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from apps.workorders.models import MONEY, WorkOrderCost, WorkOrderPart


def with_total_cost(assets: QuerySet[Any]) -> QuerySet[Any]:
    """Thêm `total_cost`: chi phí thực tế của mọi phiếu gắn trực tiếp với tài sản."""
    priced: QuerySet[Any] = assets.annotate(
        total_cost=_spent(WorkOrderPart, "price") + _spent(WorkOrderCost, "actual_price")
    )
    return priced


def _spent(model: Any, price: str) -> Coalesce:
    lines = (
        model.objects.filter(work_order__asset=OuterRef("pk"))
        .order_by()
        .values("work_order__asset")
        .annotate(total=Sum(F("actual_quantity") * F(price), output_field=MONEY))
        .values("total")
    )
    return Coalesce(Subquery(lines), Value(Decimal(0)), output_field=MONEY)
