"""Khai báo một danh sách: cột, bộ lọc, kiểu nhóm, bộ lọc sẵn, cách xem. Mọi view dùng chung."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

from django.db.models import Model, Q, QuerySet
from django.urls import reverse
from django_filters import FilterSet

from apps.core.chatter.scoping import view_permission

from .table import CellNote, QuickTab, check_table

if TYPE_CHECKING:
    from .timeline import Timeline

GroupKind = Literal["value", "day", "month", "week", "year"]
ColumnKind = Literal["text", "date", "datetime", "money", "number", "badge"]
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
    permission: str = ""
    """Quyền cần có để thấy cột. Để trống thì ai xem được danh sách cũng thấy."""
    second: Callable[[Any], CellNote | None] | None = None
    """Dòng thứ hai của ô trên bảng; không vào Excel."""
    empty: str = "–"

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
    table_columns: tuple[Column, ...] = ()
    """Cột trên màn hình khi khác `columns`. Để trống thì bảng hiện đủ `columns`."""
    quick_tabs: Mapping[str, QuickTab] = field(default_factory=dict)
    """Khoá của bộ lọc sẵn → tab trên đầu danh sách."""
    inline_filters: tuple[str, ...] = ()
    """Ô lọc hiện sẵn cạnh ô tìm. Có thì khoảng ngày chuyển vào "Bộ lọc và nhóm"."""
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
    chart_title: str = ""
    chart_total: str = ""
    """Cột trong `totals` được vẽ. Để trống thì vẽ số dòng."""
    timeline: Timeline | None = None
    """Có thì cách xem Biểu đồ vẽ đường theo thời gian thay cho cột."""
    permission_model: type[Model] | None = None
    """Bảng dùng để xét quyền, khi `model` là dòng con không có quyền riêng."""
    detail_pk: str = "pk"
    """Thuộc tính đưa vào `detail_url`; dòng con thì trỏ về phiếu của nó."""
    create_url_name: str = ""
    base: Q | None = None
    """Điều kiện cố định của danh sách, ví dụ chỉ một lớp tài sản."""
    other_views: Mapping[str, str] = field(default_factory=dict)
    """Cách xem là một trang riêng: nhãn → tên URL."""
    card_extra: Callable[[Any, Any], dict[str, Any]] = lambda item, user: {}
    """Biến thêm cho `card_template`, nhận dòng và người đang xem."""
    kanban_targets: Callable[[Any, list[Any]], list[Any]] | None = None
    """Có thì thẻ kéo thả được. Nhận người xem và các cột đang hiện, trả thêm các cột trống mà họ
    thả được vào."""

    @property
    def cards_move(self) -> bool:
        """Dùng trong template: Django tự gọi `kanban_targets` vì nó là hàm."""
        return self.kanban_targets is not None

    def columns_for(self, user: Any) -> tuple[Column, ...]:
        return tuple(c for c in self.columns if not c.permission or user.has_perm(c.permission))

    def table_columns_for(self, user: Any) -> tuple[Column, ...]:
        shown = self.table_columns or self.columns
        return tuple(c for c in shown if not c.permission or user.has_perm(c.permission))

    def queryset(self, user: Any) -> QuerySet[Any]:
        manager: Any = self.model._default_manager
        visible: QuerySet[Any] = manager.all().visible_to(user)
        return visible if self.base is None else visible.filter(self.base)

    def for_display(self, queryset: QuerySet[Any]) -> QuerySet[Any]:
        shown: QuerySet[Any] = self.annotate(queryset.select_related(*self.select_related))
        return shown

    def allows(self, user: Any, action: str = "view") -> bool:
        model = self.permission_model or self.model
        if action == "view":
            return bool(user.has_perm(view_permission(model)))
        meta = model._meta
        return bool(user.has_perm(f"{meta.app_label}.{action}_{meta.model_name}"))

    def group_by(self, key: str) -> GroupBy | None:
        return next((group for group in self.group_bys if group.key == key), None)

    @property
    def views(self) -> dict[str, str]:
        available = {
            "list": True,
            "kanban": bool(self.kanban_group),
            "calendar": self.calendar is not None,
            "chart": bool(self.chart_group) or self.timeline is not None,
        }
        return {key: label for key, label in VIEWS.items() if available[key]}

    @property
    def url(self) -> str:
        return reverse("core:list", args=[self.key])

    def item_url(self, item: Any) -> str:
        if not self.detail_url:
            return ""
        return reverse(self.detail_url, args=[getattr(item, self.detail_pk)])


_registry: dict[str, ListDefinition] = {}


def register_list(definition: ListDefinition) -> None:
    if definition.key in _registry:
        raise ValueError(f"Danh sách {definition.key} khai báo hai lần")
    if not hasattr(definition.model._default_manager.all(), "visible_to"):
        raise ValueError(f"Danh sách {definition.key}: bảng chưa có visible_to")
    check_table(definition)
    _registry[definition.key] = definition


def find_list(key: str) -> ListDefinition | None:
    return _registry.get(key)
