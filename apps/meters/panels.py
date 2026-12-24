"""Dữ liệu cho trang thông số và phần Thông số trên trang tài sản."""

from __future__ import annotations

from typing import Any

from django.core.paginator import Paginator
from django.urls import reverse
from django.utils import timezone

from apps.assets.models import Asset

from .forms import ReadingForm
from .models import Meter, MeterReading

ADD_READING = "meters.add_meterreading"
FIX_READING = "accounts.meter_entry"
"""Sửa, xoá lần đọc. Nhân viên tài sản chỉ được nhập thêm."""
PAGE_SIZE = 20


def asset_meters(asset: Asset) -> list[Meter]:
    return list(asset.meters.select_related("uom").order_by("name", "pk"))


def asset_meters_context(asset: Asset, user: Any) -> dict[str, Any]:
    """Chỉ gọi với tài sản mà `user` thấy."""
    can_view = user.has_perm("meters.view_meter")
    meters = asset_meters(asset) if can_view else []
    can_enter = user.has_perm(ADD_READING) and any(meter.enabled for meter in meters)
    return {
        "can_view_meters": can_view,
        "meters": meters,
        "entry_url": reverse("meters:entry", args=[asset.pk]) if can_enter else "",
        "create_meter_url": f"{reverse('meters:create')}?asset={asset.pk}"
        if user.has_perm("meters.add_meter")
        else "",
    }


def reading_url(reading: MeterReading) -> str:
    """Trang thông số, mở đúng trang của bảng lịch sử có lần đọc này."""
    newer = MeterReading.objects.filter(meter=reading.meter_id, pk__gt=reading.pk).count()
    page = reverse("meters:detail", args=[reading.meter_id])
    return f"{page}?page={newer // PAGE_SIZE + 1}#reading-{reading.pk}"


def detail_context(
    meter: Meter, user: Any, form: ReadingForm | None = None, page: str = "1"
) -> dict[str, Any]:
    can_enter = meter.enabled and user.has_perm(ADD_READING)
    if form is None and can_enter:
        form = ReadingForm(user=user, meter=meter, initial={"read_at": timezone.now()})
    readings_url = reverse("core:list", args=["meter-readings"])
    history = meter.readings.select_related("created_by").order_by("-pk")
    others = meter.asset.meters.filter(enabled=True).exclude(pk=meter.pk)
    return {
        "meter": meter,
        "form": form,
        "readings": Paginator(history, PAGE_SIZE).get_page(page),
        "all_url": f"{readings_url}?view=chart&meter={meter.pk}",
        "timeline_url": f"{reverse('core:list_timeline', args=['meter-readings'])}"
        f"?meter={meter.pk}",
        "entry_url": reverse("meters:entry", args=[meter.asset_id])
        if user.has_perm(ADD_READING) and others.exists()
        else "",
        "can_fix": user.has_perm(FIX_READING),
        "can_change": user.has_perm("meters.change_meter"),
        "back_url": reverse("core:list", args=["meters"]),
    }
