"""Đổi một giá trị của site cũ sang giá trị của web mới. `False` của OpenERP nghĩa là trống."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from django.utils import timezone

from .source import link_id


def moment(value: Any) -> datetime | None:
    """OpenERP lưu giờ UTC, không kèm múi giờ."""
    return datetime.fromisoformat(value).replace(tzinfo=UTC) if value else None


@dataclass(frozen=True)
class Column:
    source: str

    def read(self, value: Any) -> Any:
        raise NotImplementedError


class Text(Column):
    def read(self, value: Any) -> str:
        return "" if value is False or value is None else str(value).strip()


class Flag(Column):
    def read(self, value: Any) -> bool:
        return bool(value)


@dataclass(frozen=True)
class Moment(Column):
    required: bool = False
    """Cột không được trống: site cũ để trống thì lấy ngày tạo bản ghi."""

    def read(self, value: Any) -> datetime | None:
        return moment(value)


class Day(Column):
    def read(self, value: Any) -> date | None:
        """Cột ngày của site cũ, hoặc cột ngày giờ mà web mới chỉ giữ ngày Việt Nam."""
        if not value:
            return None
        if len(value) > 10:
            return timezone.localtime(moment(value)).date()
        return date.fromisoformat(value)


@dataclass(frozen=True)
class Number(Column):
    places: int = 2
    empty: Any = None
    """Giá trị khi trống. Cột bắt buộc có số thì đặt 0."""

    def read(self, value: Any) -> Any:
        if value is False or value is None:
            return self.empty
        return round(Decimal(str(value)), self.places)


class Whole(Column):
    def read(self, value: Any) -> int | None:
        return None if value is False or value is None else int(value)


class Override(Whole):
    """Ô ghi đè của luật: site cũ dùng −1 với nghĩa "lấy của kế hoạch"."""

    def read(self, value: Any) -> int | None:
        number = super().read(value)
        return None if number is None or number < 0 else number


@dataclass(frozen=True)
class Choice(Column):
    values: dict[str, str]
    default: str

    def read(self, value: Any) -> str:
        return self.values.get(value or "", self.default)


@dataclass(frozen=True)
class Link(Column):
    """Khoá ngoại; `read` trả id cũ, `loader` đổi thành khoá chính mới."""

    model: str
    required: bool = False

    def read(self, value: Any) -> int | None:
        return link_id(value)


@dataclass(frozen=True)
class Links(Column):
    """Liên kết nhiều-nhiều."""

    model: str

    def read(self, value: Any) -> list[int]:
        return list(value or [])
