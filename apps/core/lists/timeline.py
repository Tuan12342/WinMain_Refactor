"""Biểu đồ đường theo thời gian của một danh sách: mỗi đường là một bản ghi cha, ví dụ thông số."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

MAX_SERIES = 8
"""Quá số này thì không còn đủ màu phân biệt được."""
MAX_POINTS = 5000


@dataclass(frozen=True)
class Timeline:
    series: str
    """Khoá ngoại tách các đường."""
    moment: str
    measures: tuple[tuple[str, str], ...]
    """(trường, tên) của các số vẽ được; số đầu là mặc định."""
    describe: Callable[[list[Any]], dict[Any, tuple[str, str]]]
    """Khoá của các đường → (tên, đơn vị), theo thứ tự vẽ."""
    limits: Callable[[list[Any]], dict[Any, list[float]]] = lambda keys: {}
    """Khoá của các đường → các mức vẽ thành đường ngang trên số đo đầu tiên."""


def series_keys(timeline: Timeline, items: QuerySet[Any]) -> list[Any]:
    """Tối đa `MAX_SERIES + 1` khoá, đủ để biết là quá nhiều."""
    found = items.order_by(timeline.series).values_list(timeline.series, flat=True).distinct()
    return list(found[: MAX_SERIES + 1])


def timeline_data(timeline: Timeline, items: QuerySet[Any]) -> dict[str, Any]:
    """Các điểm mới nhất, tối đa `MAX_POINTS`. `total` lớn hơn `shown` là đã cắt bớt."""
    keys = series_keys(timeline, items)[:MAX_SERIES]
    items = items.filter(**{f"{timeline.series}__in": keys})
    fields = [name for name, _ in timeline.measures]
    rows = list(
        items.order_by(f"-{timeline.moment}", "-pk").values_list(
            timeline.series, timeline.moment, *fields
        )[:MAX_POINTS]
    )
    points: dict[Any, list[list[Any]]] = {key: [] for key in keys}
    for key, moment, *values in reversed(rows):
        # Giờ Việt Nam không kèm múi giờ, để máy đặt sai múi giờ vẫn hiện đúng.
        shown = timezone.localtime(moment).strftime("%Y-%m-%dT%H:%M:%S")
        points[key].append([shown, *(None if value is None else float(value) for value in values)])
    limits = timeline.limits(keys)
    return {
        "measures": [label for _, label in timeline.measures],
        "series": [
            {"name": name, "unit": unit, "points": points[key], "limits": limits.get(key, [])}
            for key, (name, unit) in timeline.describe(keys).items()
        ],
        "shown": len(rows),
        "total": len(rows) if len(rows) < MAX_POINTS else items.count(),
    }
