"""Kiểu số dùng chung của các bảng: tiền, số lượng."""

from __future__ import annotations

from typing import Any

from django.core.validators import MinValueValidator
from django.db import models

NOT_NEGATIVE = [MinValueValidator(0)]


def money_field(label: str) -> Any:
    return models.DecimalField(
        label, max_digits=18, decimal_places=2, default=0, validators=NOT_NEGATIVE
    )


def quantity_field(label: str) -> Any:
    return models.DecimalField(
        label, max_digits=14, decimal_places=3, default=0, validators=NOT_NEGATIVE
    )
