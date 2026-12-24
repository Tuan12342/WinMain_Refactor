"""Tra trường của bảng theo đường dẫn kiểu `work_order__asset`."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from django.core.exceptions import FieldDoesNotExist
from django.db.models import DateField, DateTimeField, Model

from .dates import day_start


def field_at(model: type[Model], path: str) -> Any:
    """Trường ở cuối đường dẫn; None nếu đường dẫn có tên không phải trường."""
    current: Any = model
    found: Any = None
    for name in path.split("__"):
        if current is None:
            return None
        try:
            found = current._meta.get_field(name)
        except FieldDoesNotExist:
            return None
        current = found.related_model
    return found


def related_model(model: type[Model], path: str) -> type[Model] | None:
    """Bảng mà đường dẫn khoá ngoại trỏ tới; None nếu đường dẫn kết thúc ở trường thường."""
    found = field_at(model, path)
    related: type[Model] | None = found.related_model if found is not None else None
    return related


def day_bound(model: type[Model], path: str, day: date) -> date | datetime:
    """Mốc đầu ngày để so với trường: trường chỉ có ngày thì so bằng ngày, không đổi múi giờ."""
    field = field_at(model, path)
    if isinstance(field, DateField) and not isinstance(field, DateTimeField):
        return day
    return day_start(day)
