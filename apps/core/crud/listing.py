"""Phần dùng chung của các bảng quản trị: tìm, dựng tiêu đề và ô."""

from __future__ import annotations

from dataclasses import dataclass
from functools import reduce
from operator import or_
from typing import Any

from django.core.exceptions import FieldDoesNotExist
from django.db.models import Model, Q, QuerySet
from django.http import HttpRequest

PAGE_SIZE = 50


@dataclass(frozen=True)
class Cell:
    value: Any
    kind: str = "text"


@dataclass(frozen=True)
class Row:
    cells: list[Cell]
    url: str | None


def search(queryset: QuerySet[Any], fields: tuple[str, ...], text: str) -> QuerySet[Any]:
    """Tìm không phân biệt hoa thường và dấu."""
    if not text:
        return queryset
    conditions = [Q(**{f"{field}__unaccent__icontains": text}) for field in fields]
    return queryset.filter(reduce(or_, conditions))


def query_text(request: HttpRequest) -> str:
    # PostgreSQL không nhận ký tự NUL trong chuỗi.
    return request.GET.get("q", "").replace("\0", "").strip()


def column_label(model: type[Model], name: str) -> str:
    try:
        label = str(getattr(model._meta.get_field(name), "verbose_name", name))
    except FieldDoesNotExist:
        # Cột không phải trường chỉ dùng cho cách viết khác của tên, ví dụ tên thụt theo cấp.
        label = "tên"
    return label[0].upper() + label[1:]


def make_cell(item: Any, name: str) -> Cell:
    display = getattr(item, f"get_{name}_display", None)
    value = display() if display else getattr(item, name)
    return Cell(value, "flag" if isinstance(value, bool) else "text")
