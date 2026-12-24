"""Ghi thông số và lần đọc.

Thứ tự khoá: cây tài sản → thông số theo id. Khoá cây trước vì `record_reading` có thể sinh phiếu,
mà lập phiếu thì cần khoá cây.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal
from functools import partial
from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.assets.models import Asset
from apps.assets.services import lock_asset_tree, reread_asset
from apps.core.chatter.services import delete_chatter, log_event, record_changes, snapshot
from apps.core.files import delete_files
from apps.planning.follow_ups import reading_corrected
from apps.planning.triggers import evaluate_meter_rules

from .labels import reading_text
from .models import Meter, MeterReading

if TYPE_CHECKING:
    from apps.accounts.models import User

GONE = "Thông số không còn, hoặc nằm ngoài Site của bạn."
READING_GONE = "Lần đọc này vừa bị xoá ở phiên khác."


def lock_meters(pks: Iterable[int]) -> None:
    """Giữ khoá tới hết transaction. Nhiều thông số thì khoá một lượt, để không bị khoá chéo."""
    lock_asset_tree()
    list(Meter.objects.select_for_update().filter(pk__in=pks).order_by("pk"))


def lock_meter(pk: int, by: User) -> Meter:
    """Khoá trước, đọc sau: tài sản có thể vừa sang Site khác."""
    lock_meters([pk])
    meter = Meter.objects.visible_to(by).filter(pk=pk).first()
    if meter is None:
        raise ValidationError(GONE)
    return meter


@transaction.atomic
def record_reading(
    meter: Meter,
    *,
    value: Decimal,
    read_at: datetime,
    notes: str,
    by: User,
    runs_rules: bool = True,
) -> MeterReading:
    """Điểm vào duy nhất của mọi lần đọc mới: nhập nhanh, nhập nhiều thông số, CSV.

    `runs_rules=False` khi file CSV còn lần đọc khác của thông số này ở dưới: luật chỉ xét lần cuối
    (người dùng chốt 2026-12-24).
    """
    current = lock_meter(meter.pk, by)
    if not current.enabled:
        raise ValidationError(f"Thông số “{current}” đang tắt nên không nhận lần đọc mới.")
    reading = MeterReading(
        meter=current,
        read_at=read_at,
        value=value,
        difference=0 if current.last_value is None else value - current.last_value,
        notes=notes,
        created_by=by,
        updated_by=by,
    )
    # Không kiểm lại khoá ngoại: vừa đọc dưới khoá, mà mỗi khoá là một câu hỏi DB cho mỗi dòng CSV.
    reading.clean_fields(exclude=["meter", "created_by", "updated_by"])
    reading.save()
    refresh_last(current)
    if runs_rules:
        evaluate_meter_rules(reading)
    return reading


@transaction.atomic
def update_reading(
    reading: MeterReading, *, value: Decimal, read_at: datetime, notes: str, by: User
) -> MeterReading:
    """Sửa lần đọc nhập sai. Không sinh lại phiếu."""
    meter, current = _lock_reading(reading, by)
    before, old_value = reading_text(current), current.value
    current.value, current.read_at, current.notes = value, read_at, notes
    current.updated_by = by
    current.clean_fields(exclude=["meter", "created_by", "updated_by"])
    current.save(update_fields=["value", "read_at", "notes", "updated_by", "updated_at"])
    _rebuild_from(meter, current.pk)
    if value != old_value:
        reading_corrected(current, old_value, value, _value_before(meter, current.pk))
    current.refresh_from_db()
    if (after := reading_text(current)) != before:
        log_event(meter, "reading", "Lần đọc", before, after, by)
    return current


@transaction.atomic
def delete_reading(reading: MeterReading, *, by: User) -> None:
    meter, current = _lock_reading(reading, by)
    pk = current.pk
    log_event(meter, "reading", "Lần đọc", reading_text(current), "", by)
    reading_corrected(current, current.value, None, _value_before(meter, pk))
    current.delete()
    _rebuild_from(meter, pk)


def _value_before(meter: Meter, pk: int) -> Decimal | None:
    before = meter.readings.filter(pk__lt=pk).order_by("-pk").first()
    return before.value if before else None


def _lock_reading(reading: MeterReading, by: User) -> tuple[Meter, MeterReading]:
    meter = lock_meter(reading.meter_id, by)
    current = meter.readings.filter(pk=reading.pk).first()
    if current is None:
        raise ValidationError(READING_GONE)
    return meter, current


def _rebuild_from(meter: Meter, pk: int) -> None:
    """Tính lại sau khi dòng `pk` đổi giá trị hoặc mất.

    Chênh lệch chỉ dựa vào dòng ngay trước, nên chỉ có dòng `pk` và dòng liền sau nó đổi.
    """
    before = meter.readings.filter(pk__lt=pk).order_by("-pk").first()
    for item in meter.readings.filter(pk__gte=pk).order_by("pk")[:2]:
        difference = item.value - before.value if before else Decimal(0)
        MeterReading.objects.filter(pk=item.pk).update(difference=difference)
        before = item
    refresh_last(meter)


def refresh_last(meter: Meter) -> None:
    """Chép hai lần nhập sau cùng vào thông số, cả DB lẫn `meter`.

    `updated_at` giữ nguyên: đây không phải sửa tay.
    """
    recent = list(meter.readings.order_by("-pk")[:2])
    last = recent[0] if recent else None
    previous = recent[1] if len(recent) > 1 else None
    values: dict[str, Any] = {
        "last_value": last and last.value,
        "last_read_at": last and last.read_at,
        "difference": last and last.difference,
        "previous_value": previous and previous.value,
        "previous_read_at": previous and previous.read_at,
    }
    Meter.objects.filter(pk=meter.pk).update(**values)
    for name, value in values.items():
        setattr(meter, name, value)


def _check_name(asset: Asset, name: str, skip: int | None = None) -> None:
    """Hai thông số cùng tên trên một tài sản thì file CSV không chỉ rõ được thông số nào."""
    same = Meter.objects.filter(asset=asset, name__iexact=name)
    if skip is not None:
        same = same.exclude(pk=skip)
    if same.exists():
        raise ValidationError({"name": "Tài sản này đã có thông số cùng tên."})


@transaction.atomic
def create_meter(*, asset: Asset, name: str, by: User, **fields: Any) -> Meter:
    lock_asset_tree()
    current = reread_asset(asset, by)
    _check_name(current, name)
    return Meter.objects.create(asset=current, name=name, created_by=by, updated_by=by, **fields)


@transaction.atomic
def update_meter(meter: Meter, *, by: User, **fields: Any) -> Meter:
    """Chỉ ghi các ô được đưa vào: giá trị cuối có thể vừa đổi ở phiên khác."""
    current = lock_meter(meter.pk, by)
    before = snapshot(current, fields)
    old_name = (current.asset_id, current.name)
    moved = "asset" in fields and fields["asset"].pk != current.asset_id
    recounted = "uom" in fields and fields["uom"].pk != current.uom_id
    if (moved or recounted) and current.readings.exists():
        raise ValidationError("Đã có lần đọc nên không đổi tài sản hay đơn vị tính được.")
    if (moved or recounted) and current.rules.exists():
        # Luật trỏ tới thông số: đổi ở đây là đổi máy của phiếu mà không qua người duyệt.
        raise ValidationError("Đang có luật bảo trì theo thông số này. Xoá luật rồi mới đổi.")
    if moved:
        fields["asset"] = reread_asset(fields["asset"], by)
    for name, value in fields.items():
        setattr(current, name, value)
    # Dữ liệu cũ có tên trùng: vẫn tắt hay đổi đơn vị được, miễn không đổi tên.
    if (current.asset_id, current.name) != old_name:
        _check_name(current.asset, current.name, current.pk)
    current.updated_by = by
    current.save(update_fields=[*fields, "updated_by", "updated_at"])
    record_changes(current, before, snapshot(current, fields), by)
    return current


@transaction.atomic
def delete_meter(meter: Meter, *, by: User) -> None:
    current = lock_meter(meter.pk, by)
    if current.readings.exists():
        raise ValidationError("Đã có lần đọc nên không xoá được. Hãy tắt “Cho phép nhập”.")
    if current.rules.exists():
        raise ValidationError("Đang có luật bảo trì theo thông số này. Xoá luật trước.")
    files = delete_chatter(current)
    current.delete()
    transaction.on_commit(partial(delete_files, files), robust=True)
