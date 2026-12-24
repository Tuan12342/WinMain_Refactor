"""Khoảng thời gian của phiếu, hiện theo đơn vị trong Cấu hình chung (FR-034)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from apps.core.models import GeneralSetting

SECONDS = {GeneralSetting.TimeUnit.HOURS: 3600, GeneralSetting.TimeUnit.MINUTES: 60}


def duration_text(start: datetime | None, end: datetime | None, unit: str) -> str:
    """Rỗng khi thiếu một trong hai mốc."""
    if start is None or end is None:
        return ""
    chosen = GeneralSetting.TimeUnit(unit)
    amount = Decimal((end - start).total_seconds()) / SECONDS[chosen]
    number = f"{amount:,.2f}".rstrip("0").rstrip(".")
    return f"{number} {chosen.label.lower()}"
