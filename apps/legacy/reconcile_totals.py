"""Các con số người dùng nhìn thấy, tính thẳng từ dòng gốc, không qua bảng ánh xạ."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any

from django.db.models import Count, F, Sum

from apps.assets.models import Asset, AssetCategory
from apps.core.models import DocumentCounter
from apps.workorders.models import WorkOrder, WorkOrderCost, WorkOrderPart
from apps.workorders.services import COUNTER

from .checks import Check, compare, compare_sets
from .context import Context
from .importer import order_numbers
from .source import Source, link_id
from .trees import parents_of


def check_totals(context: Context) -> list[Check]:
    source = context.source
    orders = source.rows("cmms.work.order")
    statuses = Counter(link_id(row["work_order_status"]) for row in orders.values())
    by_status = WorkOrder.objects.values_list("status__legacy_id").annotate(Count("pk"))
    # Lấy ngữ cảnh riêng để lý do về cây không bị ghi hai lần.
    parents = parents_of(Context(source), "cmms.asset").values()
    children = Counter(parent for parent in parents if parent)
    nested = Asset.objects.filter(legacy_id__in=children)
    numbers = order_numbers(str(row["code"] or "").strip() for row in orders.values())
    counter = DocumentCounter.objects.filter(key=COUNTER).first()
    late = bool(counter and counter.last_value >= max(numbers, default=0))
    return [
        compare("Số phiếu theo tình trạng", statuses, dict(by_status)),
        compare("Số con của tài sản", children, dict(nested.values_list("legacy_id", "numchild"))),
        compare(
            "Tổng chi phí",
            {
                "vật tư": cost(source, "cmms.wo.part.line", "price"),
                "khác": cost(source, "cmms.work.order.misc.cost", "actual_price"),
            },
            {"vật tư": total(WorkOrderPart, "price"), "khác": total(WorkOrderCost, "actual_price")},
        ),
        Check("Bộ đếm số phiếu không nhỏ hơn số lớn nhất đã dùng", 1, int(late)),
        Check("Lỗi cấu trúc cây tài sản", 0, broken(Asset)),
        Check("Lỗi cấu trúc cây danh mục", 0, broken(AssetCategory)),
        compare_sets(
            "Danh mục tài sản",
            set(source.rows("cmms.asset.category")),
            set(AssetCategory.objects.filter(legacy_id__gt=0).values_list("legacy_id", flat=True)),
        ),
    ]


def cost(source: Source, model: str, price: str) -> Decimal:
    """Làm tròn từng ô như cột của web mới rồi mới nhân."""
    return sum(
        (
            round(Decimal(str(row["actual_quantity"] or 0)), 3)
            * round(Decimal(str(row[price] or 0)), 2)
            for row in source.rows(model).values()
        ),
        Decimal(0),
    )


def total(model: Any, price: str) -> Decimal:
    rows = model.objects.filter(legacy_id__isnull=False)
    return Decimal(rows.aggregate(total=Sum(F("actual_quantity") * F(price)))["total"] or 0)


def broken(model: Any) -> int:
    return sum(len(problem) for problem in model.objects.find_problems())
