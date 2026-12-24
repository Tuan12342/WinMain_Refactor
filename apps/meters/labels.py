"""Cách gọi tên thông số và lần đọc trên màn hình và trong nhật ký."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.utils import timezone

from apps.core.formats import format_number

from .models import Meter, MeterReading

if TYPE_CHECKING:
    from django.db.models import QuerySet


def reading_text(reading: MeterReading) -> str:
    text = (
        f"{format_number(reading.value)} lúc {timezone.localtime(reading.read_at):%d-%m-%Y %H:%M}"
    )
    return f"{text} ({reading.notes})" if reading.notes else text


def meter_labels(pks: list[Any]) -> dict[Any, str]:
    """Tên các thông số, dùng cho nhóm. Tra riêng để không hỏi DB cho từng dòng."""
    return {meter.pk: str(meter) for meter in _named(pks)}


def meter_series(pks: list[Any]) -> dict[Any, tuple[str, str]]:
    """Tên và đơn vị, theo id để mỗi thông số giữ nguyên màu khi đổi khoảng ngày."""
    return {
        meter.pk: (str(meter), str(meter.uom))
        for meter in _named(pks).select_related("uom").order_by("pk")
    }


def _named(pks: list[Any]) -> QuerySet[Meter]:
    found: QuerySet[Meter] = Meter.objects.filter(pk__in=pks).select_related("asset")
    return found.order_by("name", "asset__name", "pk")
