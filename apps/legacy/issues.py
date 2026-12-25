"""Dữ liệu cũ không nạp nguyên trạng được. Mỗi chỗ một dòng, để người dùng xem lại."""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import astuple, dataclass, field, fields
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Issue:
    kind: str
    model: str
    legacy_id: int
    column: str
    original: str
    action: str


@dataclass
class Issues:
    rows: list[Issue] = field(default_factory=list)

    def add(
        self, kind: str, model: str, legacy_id: int, column: str, original: Any, action: str
    ) -> None:
        self.rows.append(Issue(kind, model, legacy_id, column, str(original), action))

    def counts(self) -> dict[str, int]:
        return dict(sorted(Counter(row.kind for row in self.rows).items()))

    def write(self, path: Path) -> None:
        # Có BOM để Excel đọc đúng tiếng Việt.
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow([item.name for item in fields(Issue)])
            writer.writerows([safe(value) for value in astuple(row)] for row in self.rows)


def safe(value: Any) -> Any:
    """Ô bắt đầu bằng dấu này bị Excel coi là công thức."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value
