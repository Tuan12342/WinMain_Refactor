from __future__ import annotations

from .models import WorkOrder
from .statuses import Status

NOT_PRINTABLE = frozenset(
    {
        Status.REQUESTED,
        Status.PAUSED,
        Status.DRAFT,
        Status.DONE,
        Status.CANCELLED,
        Status.CHECKED,
    }
)
"""In M1, M2 ẩn ở các trạng thái này (reference-rules.md mục 3)."""


def may_print(order: WorkOrder) -> bool:
    return order.status.code not in NOT_PRINTABLE
