"""Đọc trạng thái của danh sách từ URL.

URL là dữ liệu của người dùng: chỉ nhận tên đã khai báo, giá trị sai thì bỏ và báo lại. Dữ liệu
luôn bắt đầu từ `definition.queryset(user)`, nên link được chia sẻ chạy theo phạm vi người mở.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from django.db.models import F, QuerySet
from django.http import QueryDict

from apps.core.crud.listing import search

from .chips import Chip, chips_of
from .dates import parse_day
from .definition import MAX_GROUP_LEVELS, GroupBy, ListDefinition, find_list
from .paths import day_bound

if TYPE_CHECKING:
    from apps.core.models import SavedFilter

MAX_VALUES = 50
MAX_TEXT = 200


class ListState:
    def __init__(self, definition: ListDefinition, user: Any, raw: QueryDict) -> None:
        self.definition = definition
        self.user = user
        self.ignored: list[str] = []
        """Tên các bộ lọc có giá trị sai nên không được dùng."""
        self.rejected: dict[str, str | list[str]] = {}
        """Chính các giá trị sai đó. Chuyển trang phải mang theo để trang đích báo được."""
        # PostgreSQL không nhận ký tự NUL trong chuỗi.
        given = {
            key: [text for value in raw.getlist(key) if (text := value.replace("\0", "").strip())]
            for key in raw
        }
        self.query = first(given, "q")[:MAX_TEXT]
        self.presets = [key for key in unique(given.get("preset", [])) if key in definition.presets]
        self.view = first(given, "view")
        if self.view not in definition.views:
            self.view = "list"
        self.groups = self._read_groups(given)
        self.sort = self._read_sort(first(given, "sort"))
        self._read_dates(given)
        self._read_filters(given)

    @staticmethod
    def of_saved(saved: SavedFilter, user: Any) -> ListState:
        """Trạng thái của bộ lọc đã lưu, kiểm lại theo khai báo và quyền hiện tại."""
        definition = find_list(saved.list_key)
        if definition is None:
            raise ValueError(f"Không có danh sách {saved.list_key}")
        raw = QueryDict(mutable=True)
        for key, values in saved.params.items():
            raw.setlist(key, [str(value) for value in values])
        return ListState(definition, user, raw)

    @staticmethod
    def from_saved(saved: SavedFilter, user: Any) -> str:
        """Chuỗi truy vấn của bộ lọc đã lưu.

        Giá trị không còn dùng được vẫn nằm trong chuỗi, để trang danh sách báo cho người xem.
        """
        state = ListState.of_saved(saved, user)
        return state.query_string(**state.rejected)

    def _read_groups(self, given: Mapping[str, list[str]]) -> list[GroupBy]:
        keys = unique(key for value in given.get("group", []) for key in value.split(","))
        found = [group for key in keys if (group := self.definition.group_by(key))]
        return found[:MAX_GROUP_LEVELS]

    def _read_sort(self, value: str) -> str:
        sortable = {column.key for column in self.definition.columns_for(self.user) if column.sort}
        return value if value.removeprefix("-") in sortable else ""

    def _read_dates(self, given: Mapping[str, list[str]]) -> None:
        fields = self.definition.date_fields
        self.date_field = first(given, "date_field")
        if self.date_field not in fields:
            self.date_field = next(iter(fields), "")
        self.date_from = self._read_day(given, "date_from", "Từ ngày")
        self.date_to = self._read_day(given, "date_to", "Đến ngày")

    def _read_day(self, given: Mapping[str, list[str]], name: str, label: str) -> date | None:
        text = first(given, name)
        day = parse_day(text) if text and self.date_field else None
        if text and day is None:
            self.ignored.append(label)
            self.rejected[name] = text[:MAX_TEXT]
        return day

    def _read_filters(self, given: Mapping[str, list[str]]) -> None:
        names = self.definition.filterset.base_filters
        data = QueryDict(mutable=True)
        for name in names:
            if values := given.get(name):
                data.setlist(name, [value[:MAX_TEXT] for value in values[:MAX_VALUES]])
        self.filterset = self.definition.filterset(
            data, queryset=self.definition.queryset(self.user), user=self.user
        )
        form = self.filterset.form
        for name in form.errors:
            if name in names:
                self.ignored.append(str(form.fields[name].label))
                self.rejected[name] = data.getlist(name)
        self.filters = {
            name: data.getlist(name) for name in names if name in data and name not in form.errors
        }

    # Dữ liệu

    def queryset(self, presets: list[str] | None = None) -> QuerySet[Any]:
        """Đúng những dòng người xem đang thấy, chưa sắp xếp, chưa có cột tính thêm.

        `presets` thay cho các bộ lọc sẵn trên URL, để đếm số dòng của từng tab.
        """
        definition = self.definition
        items: QuerySet[Any] = search(self.filterset.qs, definition.search, self.query)
        for key in self.presets if presets is None else presets:
            items = items.filter(definition.presets[key].condition(self.user))
        if self.date_from:
            start = day_bound(definition.model, self.date_field, self.date_from)
            items = items.filter(**{f"{self.date_field}__gte": start})
        if self.date_to:
            after = self.date_to + timedelta(days=1)
            end = day_bound(definition.model, self.date_field, after)
            items = items.filter(**{f"{self.date_field}__lt": end})
        return items

    def ordered(self, items: QuerySet[Any]) -> QuerySet[Any]:
        column = next(
            (c for c in self.definition.columns if c.key == self.sort.removeprefix("-")), None
        )
        if column is None or column.sort is None:
            return items.order_by(self.definition.default_sort, "-pk")
        key = F(column.sort)
        order = key.desc if self.sort.startswith("-") else key.asc
        return items.order_by(order(nulls_last=True), "-pk")

    # URL

    @property
    def params(self) -> QueryDict:
        """Dạng chuẩn của trạng thái. Luôn có `view` để khác với URL trống (bộ lọc mặc định)."""
        params = QueryDict(mutable=True)
        params["view"] = self.view
        if self.query:
            params["q"] = self.query
        if self.presets:
            params.setlist("preset", self.presets)
        for name, values in self.filters.items():
            params.setlist(name, values)
        if self.groups:
            params["group"] = ",".join(group.key for group in self.groups)
        if self.date_from or self.date_to or {"date_from", "date_to"} & self.rejected.keys():
            params["date_field"] = self.date_field
        if self.date_from:
            params["date_from"] = self.date_from.isoformat()
        if self.date_to:
            params["date_to"] = self.date_to.isoformat()
        if self.sort:
            params["sort"] = self.sort
        return params

    def query_string(self, **changes: str | list[str]) -> str:
        """Chuỗi truy vấn hiện tại với vài tham số được thay; giá trị trống thì bỏ tham số đó."""
        params = self.params
        for key, value in changes.items():
            params.setlist(key, value if isinstance(value, list) else [value])
        kept = QueryDict(mutable=True)
        for key, values in params.lists():
            if present := [value for value in values if value]:
                kept.setlist(key, present)
        return kept.urlencode(safe=",")

    def url(self, **changes: str | list[str]) -> str:
        return f"{self.definition.url}?{self.query_string(**changes)}"

    def chips(self) -> list[Chip]:
        return chips_of(self)


def first(given: Mapping[str, list[str]], key: str) -> str:
    return next(iter(given.get(key, [])), "")


def unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))
