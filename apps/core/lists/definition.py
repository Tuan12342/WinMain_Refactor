"""Khai báo một danh sách: cột, bộ lọc, kiểu nhóm, bộ lọc sẵn, cách xem. Mọi view dùng chung."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from django.db.models import Model, Q, QuerySet
from django.urls import reverse
from django_filters import FilterSet

from apps.core.chatter.scoping import view_permission

GroupKind = Literal["value", "month", "week", "year"]
ColumnKind = Literal["text", "datetime", "money", "badge"]
VIEWS = {"list": "Danh sách", "kanban": "Kanban", "calendar": "Lịch", "chart": "Biểu đồ"}
MAX_GROUP_LEVELS = 3


@dataclass(frozen=True)
class Column:
    path: str
    """Đường dẫn thuộc tính từ một dòng, ví dụ `asset.name`."""
    label: str
    sort: str | None = None
    """Trường dùng để sắp xếp. Để trống thì không sắp xếp được theo cột này."""
    kind: ColumnKind = "text"

    @property
    def key(self) -> str:
        return self.path.replace(".", "_")

    def value(self, item: Any) -> Any:
        for name in self.path.split("."):
            item = getattr(item, name, None)
            if item is None:
                return None
        return item


@dataclass(frozen=True)
class GroupBy:
    key: str
    label: str
    field: str
    kind: GroupKind = "value"
    expression: Any = None
    """Biểu thức tính `field` khi nó không phải trường có sẵn."""
    labels: Callable[[list[Any]], dict[Any, str]] | None = None
    """Tên hiện ra của từng giá trị, đã theo thứ tự muốn hiện. Khoá ngoại thì tự tra."""


@dataclass(frozen=True)
class Preset:
    label: str
    condition: Callable[[Any], Q]
    """Nhận người đang xem, trả điều kiện lọc."""
    group: str = ""
    """Kiểu nhóm bật kèm khi bấm bộ lọc này."""


@dataclass(frozen=True)
class Tone:
    css: str
    label: str = ""
    """Chữ đi kèm màu; để trống khi cột khác đã nói rõ."""


@dataclass(frozen=True)
class CalendarSource:
    start: str
    end: str


@dataclass(frozen=True)
class ListDefinition:
    key: str
    model: type[Model]
    title: str
    noun: str
    columns: tuple[Column, ...]
    filterset: type[FilterSet]
    search: tuple[str, ...]
    group_bys: tuple[GroupBy, ...] = ()
    presets: Mapping[str, Preset] = field(default_factory=dict)
    date_fields: Mapping[str, str] = field(default_factory=dict)
    """Trường ngày → tên. Trường đầu là mặc định."""
    totals: Mapping[str, str] = field(default_factory=dict)
    """Cột tính thêm, được cộng lại ở tiêu đề nhóm → tên."""
    annotate: Callable[[Any], Any] = lambda queryset: queryset
    """Thêm các cột tính thêm vào queryset."""
    select_related: tuple[str, ...] = ()
    default_sort: str = "-pk"
    detail_url: str = ""
    tone: Callable[[Any], Tone | None] = lambda item: None
    kanban_group: str = ""
    card_template: str = ""
    row_template: str = ""
    """Cách hiện một dòng trên màn hình hẹp."""
    calendar: CalendarSource | None = None
    chart_group: str = ""

    def queryset(self, user: Any) -> QuerySet[Any]:
        manager: Any = self.model._default_manager
        visible: QuerySet[Any] = manager.all().visible_to(user)
        return visible

    def for_display(self, queryset: QuerySet[Any]) -> QuerySet[Any]:
        shown: QuerySet[Any] = self.annotate(queryset.select_related(*self.select_related))
        return shown

    def allows(self, user: Any, action: str = "view") -> bool:
        if action == "view":
            return bool(user.has_perm(view_permission(self.model)))
        meta = self.model._meta
        return bool(user.has_perm(f"{meta.app_label}.{action}_{meta.model_name}"))

    def group_by(self, key: str) -> GroupBy | None:
        return next((group for group in self.group_bys if group.key == key), None)

    @property
    def views(self) -> dict[str, str]:
        available = {
            "list": True,
            "kanban": bool(self.kanban_group),
            "calendar": self.calendar is not None,
            "chart": bool(self.chart_group),
        }
        return {key: label for key, label in VIEWS.items() if available[key]}

    @property
    def url(self) -> str:
        return reverse("core:list", args=[self.key])

    def item_url(self, item: Any) -> str:
        return reverse(self.detail_url, args=[item.pk]) if self.detail_url else ""


_registry: dict[str, ListDefinition] = {}


def register_list(definition: ListDefinition) -> None:
    if definition.key in _registry:
        raise ValueError(f"Danh sách {definition.key} khai báo hai lần")
    if not hasattr(definition.model._default_manager.all(), "visible_to"):
        raise ValueError(f"Danh sách {definition.key}: bảng chưa có visible_to")
    _registry[definition.key] = definition


def find_list(key: str) -> ListDefinition | None:
    return _registry.get(key)
