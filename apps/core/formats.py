"""Cách viết số cho người đọc."""

from __future__ import annotations

from decimal import Decimal


def trimmed(value: Decimal, places: int) -> str:
    """1234567.50 → 1,234,567.5; số nguyên thì không có phần lẻ."""
    text = f"{value:,.{places}f}"
    return text.rstrip("0").rstrip(".") if places else text


def format_number(value: Decimal | None) -> str:
    """Số đo: giữ tới ba chữ số lẻ, bằng đúng số lẻ được lưu."""
    return "–" if value is None else trimmed(value, 3)
