from __future__ import annotations

from django.db.models import Q

from apps.core.lists.definition import Column, GroupBy, ListDefinition, Preset, register_list

from .filters import StockItemFilterSet
from .models import StockItem

register_list(
    ListDefinition(
        key="stock",
        model=StockItem,
        title="Tồn kho",
        noun="dòng tồn",
        columns=(
            Column("part.code", "Mã vật tư", "part__code"),
            Column("part.name", "Tên vật tư", "part__name"),
            Column("warehouse", "Kho", "warehouse__name"),
            Column("quantity", "Tồn", "quantity", "number"),
            Column("uom", "ĐVT", "uom__name"),
            Column("erp_code", "Mã ERP", "erp_code"),
            Column("report.reported_at", "Tính đến", "report__reported_at", "datetime"),
        ),
        filterset=StockItemFilterSet,
        search=("part__name", "part__code", "erp_code"),
        group_bys=(GroupBy("warehouse", "Kho", "warehouse"), GroupBy("uom", "ĐVT", "uom")),
        presets={
            "in-stock": Preset("Còn hàng", lambda user: Q(quantity__gt=0)),
            "empty": Preset("Hết hàng", lambda user: Q(quantity__lte=0)),
        },
        select_related=("part", "warehouse", "uom", "report"),
        default_sort="part__name",
        row_template="inventory/stock_row.html",
    )
)
