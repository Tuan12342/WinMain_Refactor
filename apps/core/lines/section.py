"""Bảng dòng con sửa tại chỗ: khai báo cột và form, dùng chung cho phiếu, tài sản và BOM."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from apps.core.forms import AuditedModelForm
from apps.core.lists.definition import Column


@dataclass(frozen=True)
class LineSection:
    key: str
    """Vừa là tên quan hệ trên bản ghi chính, vừa nằm trên URL."""
    title: str
    noun: str
    form_class: type[AuditedModelForm]
    columns: tuple[Column, ...]
    rows: Callable[[Any], Any]
    """Nhận quan hệ dòng con, trả queryset đủ cột để hiện."""
    source: str = ""
    """Ô chọn danh mục; chọn xong thì điền sẵn các ô trong `fills`."""
    fills: tuple[str, ...] = ()
    has_totals: bool = False


@dataclass
class LinePanel:
    """Một bảng dòng con sẵn sàng để hiện."""

    section: LineSection
    owner: Any
    url: str
    """Địa chỉ của bảng; địa chỉ của một dòng là nó cộng id dòng."""
    can_edit: bool
    can_delete: bool
    form: Any = None
    """Form đang mở; None là không dòng nào đang sửa."""
    problem: str = ""

    def __post_init__(self) -> None:
        self.items = list(self.section.rows(getattr(self.owner, self.section.key)))
        self.editing = self.form.instance.pk if self.form else None

    @property
    def focus_id(self) -> str:
        """Ô nhận con trỏ sau khi bảng được thay, để người dùng bàn phím không bị lạc."""
        if self.form is None:
            return f"{self.section.key}_add"
        name = next(iter(self.form.errors), "") or getattr(self.form, "focus", "")
        if name not in self.form.fields:
            name = next(iter(self.form.fields))
        return str(self.form[name].id_for_label)

    @property
    def rows(self) -> list[tuple[Any, list[tuple[Column, Any]]]]:
        return [
            (item, [(column, column.value(item)) for column in self.section.columns])
            for item in self.items
        ]

    @property
    def is_adding(self) -> bool:
        return self.form is not None and self.editing is None

    @property
    def form_url(self) -> str:
        return self.url if self.is_adding else f"{self.url}{self.editing}/"

    @property
    def width(self) -> int:
        return len(self.section.columns) + 1

    @property
    def totals(self) -> dict[str, Decimal]:
        return {
            "planned": sum((item.planned_total for item in self.items), Decimal(0)),
            "actual": sum((item.actual_total for item in self.items), Decimal(0)),
        }
