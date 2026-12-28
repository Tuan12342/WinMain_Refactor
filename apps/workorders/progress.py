"""Các bước của một phiếu trên thanh tiến trình."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .statuses import Status


@dataclass(frozen=True)
class Step:
    label: str
    state: Literal["done", "current", "todo"]


STEPS: tuple[tuple[str, frozenset[Status]], ...] = (
    ("Kiểm tra", frozenset({Status.REQUESTED, Status.DRAFT})),
    ("Duyệt mở", frozenset({Status.CHECKED})),
    (
        "Thực hiện",
        frozenset(
            {
                Status.OPEN,
                Status.REASSIGNED,
                Status.REASSIGN_REFUSED,
                Status.IN_PROGRESS,
                Status.PAUSED,
                Status.WAITING_PARTS,
                Status.WAITING_REASSIGN,
                Status.CLOSE_REFUSED,
            }
        ),
    ),
    ("Duyệt đóng", frozenset({Status.WAITING_CLOSE_CHECK, Status.WAITING_CLOSE})),
    ("Hoàn thành", frozenset({Status.DONE})),
)


def steps_of(code: int) -> list[Step]:
    """Rỗng với phiếu đã huỷ: phiếu đó không đi tiếp bước nào."""
    current = next((i for i, (_, codes) in enumerate(STEPS) if code in codes), None)
    if current is None:
        return []
    return [
        Step(label, "done" if i < current else "current" if i == current else "todo")
        for i, (label, _) in enumerate(STEPS)
    ]
