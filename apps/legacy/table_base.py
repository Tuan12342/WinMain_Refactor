"""Khai báo một bảng cũ thành một bảng mới, và các cột nhiều bảng cùng có."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .columns import Column, Link, Links, Number, Text


@dataclass(frozen=True)
class Table:
    legacy: str
    target: Any
    columns: Mapping[str, Column]
    links: Mapping[str, Links] = field(default_factory=dict)
    late: Mapping[str, Link] = field(default_factory=dict)
    """Khoá ngoại trỏ vòng: ghi sau khi mọi bảng liên quan đã nạp."""
    offset: int = 0
    """Cộng vào id cũ khi nhiều bảng cũ dồn vào một bảng mới, để id không trùng nhau."""
    derived: tuple[str, ...] = ()
    """Cột do các lớp `*Rules` tính ra, không chép thẳng từ cột cũ."""


NAME: dict[str, Column] = {"name": Text("name")}
CODED = NAME | {"code": Text("code"), "description": Text("description")}
DESCRIBED = NAME | {"description": Text("description")}
PART: dict[str, Column] = {
    "part": Link("product_id", "product.product", required=True),
    "quantity": Number("suggest_quantity", 3, 0),
    "price": Number("price", 2, 0),
    "uom": Link("uom_id", "product.uom"),
}
