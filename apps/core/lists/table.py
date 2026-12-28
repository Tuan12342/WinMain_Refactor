"""Phần khai báo chỉ dùng cho trang danh sách: bảng thu gọn, tab, ô lọc hiện sẵn.

Excel, sắp xếp và ô ở Bảng làm việc vẫn theo `ListDefinition.columns`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .definition import ListDefinition


@dataclass(frozen=True)
class CellNote:
    """Dòng thứ hai của một ô."""

    text: str
    is_late: bool = False


@dataclass(frozen=True)
class QuickTab:
    label: str
    offered: Callable[[Any], bool] = lambda user: True
    """Người nào thấy tab. Không thấy tab thì bộ lọc sẵn cùng khoá vẫn dùng được."""
    is_alert: bool = False
    """Số tô đỏ khi lớn hơn 0."""
    wider: str = ""
    """Khoá của bộ lọc sẵn rộng hơn, mở được bằng liên kết khi đang ở tab này."""
    wider_label: str = ""


def check_table(definition: ListDefinition) -> None:
    """Báo lỗi khai báo ngay lúc khởi động, không đợi người dùng bấm vào cột."""
    paths = {column.path for column in definition.columns}
    wider = {tab.wider for tab in definition.quick_tabs.values() if tab.wider}
    problems = {
        "cột không có trong columns": {c.path for c in definition.table_columns} - paths,
        "tab không phải bộ lọc sẵn": definition.quick_tabs.keys() - definition.presets.keys(),
        "bộ lọc rộng hơn không tồn tại": wider - definition.presets.keys(),
        "ô lọc không tồn tại": set(definition.inline_filters)
        - definition.filterset.base_filters.keys(),
    }
    for problem, names in problems.items():
        if names:
            raise ValueError(f"Danh sách {definition.key}: {problem}: {', '.join(sorted(names))}")
