from __future__ import annotations

from collections import defaultdict
from typing import Any

from .models import MeterRule


def meter_limits(keys: list[Any]) -> dict[Any, list[float]]:
    """Ngưỡng của các luật đang có hiệu lực, theo từng thông số."""
    rules = MeterRule.objects.generating().filter(meter__in=keys, mode=MeterRule.Mode.WHEN)
    limits: dict[Any, list[float]] = defaultdict(list)
    for meter, threshold in rules.order_by("threshold").values_list("meter", "threshold"):
        if float(threshold) not in limits[meter]:
            limits[meter].append(float(threshold))
    return limits
