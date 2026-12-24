"""Số liệu của biểu đồ cột, dùng cho trang danh sách và ô biểu đồ trên Bảng làm việc."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.db.models import QuerySet

from .dates import next_period, parse_day
from .grouping import groups_of
from .state import ListState

MAX_BARS = 20
"""Nhóm theo tài sản có thể ra hàng nghìn cột; biểu đồ vẽ các cột lớn nhất, bảng dưới có đủ."""


def bars_of(state: ListState, items: QuerySet[Any]) -> dict[str, Any]:
    definition = state.definition
    by = definition.group_by(definition.chart_group)
    assert by is not None  # noqa: S101 (lỗi khai báo, không phải dữ liệu vào)
    bars: list[dict[str, Any]] = []
    total_key = definition.chart_total
    for group in groups_of(definition, items, by, with_totals=bool(total_key)):
        url = ""
        if start := parse_day(group.value):
            last = next_period(by.kind, start) - timedelta(days=1)
            # Chỉ có một khoảng ngày trên URL; đang lọc sẵn thì link này sẽ làm rộng thêm.
            if not (state.date_from or state.date_to):
                url = state.url(
                    view="list",
                    date_field=by.field,
                    date_from=start.isoformat(),
                    date_to=last.isoformat(),
                )
        value: Any = group.count
        if total_key:
            value = group.totals[list(definition.totals).index(total_key)]
        bars.append({"label": group.label, "count": group.count, "value": float(value), "url": url})
    if by.kind == "value":
        bars.sort(key=lambda bar: bar["value"], reverse=True)
    return {
        "bars": bars,
        "drawn": bars[:MAX_BARS] if by.kind == "value" else bars,
        "chart_label": by.label,
        "chart_measure": definition.totals.get(total_key) or f"Số {definition.noun}",
    }
