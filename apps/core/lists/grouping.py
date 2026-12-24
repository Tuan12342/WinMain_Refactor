"""Nhóm nhiều cấp. Mỗi lần chỉ tính một cấp: đếm và cộng tổng bằng một truy vấn."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from django.core.exceptions import FieldDoesNotExist
from django.db.models import Count, F, Model, Q, QuerySet, Sum
from django.db.models.functions import TruncMonth, TruncWeek, TruncYear
from django.http import Http404
from django.utils import timezone

from .dates import day_start, next_period, parse_day, period_label, period_start
from .definition import GroupBy, ListDefinition

EMPTY_LABEL = "(Chưa có)"
TRUNCATE = {"month": TruncMonth, "week": TruncWeek, "year": TruncYear}


@dataclass(frozen=True)
class Group:
    value: str
    """Giá trị trên URL; chuỗi rỗng là nhóm “(Chưa có)”."""
    label: str
    count: int
    totals: list[Decimal]


def groups_of(
    definition: ListDefinition, items: QuerySet[Any], group: GroupBy, *, with_totals: bool = True
) -> list[Group]:
    items = prepare(items, group)
    totals = list(definition.totals) if with_totals else []
    if totals:
        items = definition.annotate(items)
    key = F(group.field) if group.kind == "value" else TRUNCATE[group.kind](group.field)
    rows = list(
        items.order_by()
        .values(group_key=key)
        .annotate(
            group_count=Count("pk"),
            **{f"total_{index}": Sum(name) for index, name in enumerate(totals)},
        )
    )
    merged: dict[Any, Group] = {}
    labels = labels_of(
        definition.model,
        group,
        [row["group_key"] for row in rows if not is_empty(row["group_key"])],
    )
    order = {value: index for index, value in enumerate(labels)}
    for row in rows:
        # NULL và chuỗi rỗng đều là chưa có, phải gộp thành một nhóm.
        value = None if is_empty(row["group_key"]) else row["group_key"]
        sums = [row[f"total_{index}"] or Decimal(0) for index in range(len(totals))]
        previous = merged.get(value)
        merged[value] = Group(
            url_value(group, value),
            EMPTY_LABEL if value is None else labels[value],
            row["group_count"] + (previous.count if previous else 0),
            [a + b for a, b in zip(sums, previous.totals, strict=True)] if previous else sums,
        )
    return [merged[value] for value in sorted(merged, key=lambda v: order.get(v, len(order)))]


def with_empty_groups(
    definition: ListDefinition, group: GroupBy, groups: list[Group], extra: list[Any]
) -> list[Group]:
    """Thêm nhóm chưa có dòng nào, giữ đúng thứ tự hiện. Chỉ dùng cho nhóm theo khoá ngoại."""
    found = {item.value: item for item in groups}
    missing = [value for value in extra if str(value) not in found]
    if not missing:
        return groups
    labels = labels_of(definition.model, group, [*filter(None, found), *missing])
    listed = [
        found.get(str(value)) or Group(str(value), label, 0, []) for value, label in labels.items()
    ]
    return [*listed, *(item for item in groups if not item.value)]


def narrow(items: QuerySet[Any], group: GroupBy, value: str) -> QuerySet[Any]:
    """Chỉ giữ các dòng của một nhóm."""
    items = prepare(items, group)
    if group.kind != "value":
        if not value:
            return items.filter(**{f"{group.field}__isnull": True})
        start = parse_day(value)
        if start is None or start != period_start(group.kind, start):
            raise Http404
        return items.filter(
            **{
                f"{group.field}__gte": day_start(start),
                f"{group.field}__lt": day_start(next_period(group.kind, start)),
            }
        )
    is_text = group.expression is not None or related_model(items.model, group.field) is None
    if not value:
        empty = Q(**{f"{group.field}__isnull": True})
        return items.filter(empty | Q(**{group.field: ""}) if is_text else empty)
    if not is_text and not (value.isascii() and value.isdigit() and len(value) < 19):
        raise Http404
    return items.filter(**{group.field: value})


def prepare(items: QuerySet[Any], group: GroupBy) -> QuerySet[Any]:
    if group.expression is None:
        return items
    annotated: QuerySet[Any] = items.annotate(**{group.field: group.expression})
    return annotated


def is_empty(value: Any) -> bool:
    return value is None or value == ""


def url_value(group: GroupBy, value: Any) -> str:
    if value is None:
        return ""
    return local_day(value).isoformat() if group.kind != "value" else str(value)


def local_day(moment: Any) -> date:
    return timezone.localtime(moment).date()


def labels_of(model: type[Model], group: GroupBy, values: list[Any]) -> dict[Any, str]:
    """Tên của từng giá trị, theo thứ tự hiện."""
    if group.kind != "value":
        return {value: period_label(group.kind, local_day(value)) for value in sorted(values)}
    if group.labels is not None:
        return group.labels(values)
    related = related_model(model, group.field)
    if related is None:
        return {value: str(value) for value in sorted(values, key=str)}
    found = related._default_manager.filter(pk__in=values)
    return {item.pk: str(item) for item in found}


def related_model(model: type[Model], path: str) -> type[Model] | None:
    """Bảng mà đường dẫn khoá ngoại trỏ tới; None nếu đường dẫn kết thúc ở trường thường."""
    current: Any = model
    for name in path.split("__"):
        try:
            current = current._meta.get_field(name).related_model
        except FieldDoesNotExist:
            return None
        if current is None:
            return None
    found: type[Model] = current
    return found
