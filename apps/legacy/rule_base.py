"""Phần chung của các lớp tính cột `derived`."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .columns import moment
from .context import Context, Note
from .source import Row


class Rules:
    """Gọi lần lượt cho từng dòng, theo thứ tự id. `values`: tên cột trong DB → giá trị."""

    legacy = ""

    def __init__(self, context: Context) -> None:
        self.context = context

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        raise NotImplementedError

    def issue(self, kind: str, row: Row, column: str, action: str) -> None:
        self.context.issue(kind, self.legacy, row, column, action)

    def end_after(self, row: Row, start: str, end: str, label: str) -> datetime | None:
        """Ngày kết thúc, hoặc trống nếu nó đứng trước ngày bắt đầu (KB-01)."""
        first, last = moment(row[start]), moment(row[end])
        if first is None or last is None or last >= first:
            return last
        self.issue("Kết thúc trước bắt đầu", row, end, "Để trống, giá trị gốc ghi vào nhật ký")
        self.context.notes.append(Note(self.legacy, row["id"], label, last))
        return None


def once(used: set[Any], value: Any) -> bool:
    """`value` chưa ai dùng thì giữ chỗ luôn."""
    if value in used:
        return False
    used.add(value)
    return True


def text(value: Any) -> str:
    return str(value or "").strip()
