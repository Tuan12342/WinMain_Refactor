from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.assets.fields import ScopedModelChoiceField
from apps.assets.models import Asset
from apps.core.forms import (
    ActiveChoicesForm,
    AuditedModelForm,
    StyledFormMixin,
    moment_input,
    trim_decimals,
    widget_class,
)
from apps.core.lists.lookups import LookupSelect

from .models import Meter, MeterReading
from .services import create_meter, lock_meters, record_reading, update_meter, update_reading


class MeterForm(ActiveChoicesForm):
    asset = ScopedModelChoiceField(
        Asset.objects.all(), label="Tài sản", widget=LookupSelect("assets")
    )

    class Meta:
        model = Meter
        fields = ("asset", "name", "uom", "enabled")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.readings.exists():
            for name in ("asset", "uom"):
                self.fields[name].disabled = True
                self.fields[name].help_text = "Đã có lần đọc nên không đổi được."

    def save(self, commit: bool = True) -> Meter:
        if self.instance.pk is None:
            return create_meter(by=self.user, **self.cleaned_data)
        changed = {name: self.cleaned_data[name] for name in self.changed_data}
        return update_meter(self.instance, by=self.user, **changed)


class ReadingForm(AuditedModelForm):
    """Nhập nhanh một lần đọc cho `meter`, hoặc sửa lần đọc đã có."""

    is_last = True
    """File CSV có nhiều dòng của một thông số thì chỉ dòng cuối được xét luật sinh phiếu."""

    class Meta:
        model = MeterReading
        fields = ("read_at", "value", "notes")
        widgets = {"read_at": moment_input()}

    def __init__(self, *args: Any, meter: Meter | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.meter = meter
        self.fields["value"].widget.attrs["inputmode"] = "decimal"
        trim_decimals(self, "value")

    def clean_read_at(self) -> Any:
        """Ô nhập chỉ tới phút. Không đổi phút thì giữ nguyên số giây đang lưu."""
        given, stored = self.cleaned_data["read_at"], self.initial.get("read_at")
        if self.instance.pk and stored and stored.replace(second=0, microsecond=0) == given:
            return stored
        return given

    def save(self, commit: bool = True) -> MeterReading:
        data = {name: self.cleaned_data[name] for name in ("read_at", "value", "notes")}
        if self.instance.pk:
            return update_reading(self.instance, by=self.user, **data)
        if self.meter is None:
            raise ValueError("Chưa biết nhập cho thông số nào")
        return record_reading(self.meter, by=self.user, runs_rules=self.is_last, **data)


class ReadingImportForm(ReadingForm):
    """Một dòng của file CSV. Thông số được chỉ ra bằng tài sản và tên."""

    field_order = ("asset", "meter_name", "read_at", "value", "notes")
    asset = ScopedModelChoiceField(
        Asset.objects.all(), label="Tài sản", widget=LookupSelect("assets")
    )
    meter_name = forms.CharField(label="Tên thông số", max_length=255)

    def clean(self) -> dict[str, Any]:
        data = super().clean() or self.cleaned_data
        asset, name = data.get("asset"), data.get("meter_name")
        if asset is None or not name:
            return data
        found = list(Meter.objects.filter(asset=asset, name__iexact=name)[:2])
        if not found:
            self.add_error("meter_name", f"Tài sản này không có thông số “{name}”.")
        elif len(found) > 1:
            self.add_error("meter_name", f"Tài sản này có nhiều thông số tên “{name}”.")
        elif not found[0].enabled:
            self.add_error("meter_name", f"Thông số “{name}” đang tắt.")
        else:
            self.meter = found[0]
        return data


def lock_imported(rows: list[ReadingImportForm]) -> None:
    last = {row.meter.pk: row for row in rows if row.meter}
    for row in rows:
        row.is_last = row.meter is not None and last[row.meter.pk] is row
    lock_meters(last)


@dataclass(frozen=True)
class EntryRow:
    meter: Meter
    value: Any
    notes: Any


class EntryForm(StyledFormMixin):
    """Nhập liên tiếp nhiều thông số của một tài sản, chung một ngày đọc. Ô trống thì bỏ qua."""

    read_at = forms.DateTimeField(label="Ngày đọc", widget=moment_input(), initial=timezone.now)

    def __init__(self, *args: Any, meters: list[Meter], user: Any, **kwargs: Any) -> None:
        self.meters, self.user = meters, user
        super().__init__(*args, **kwargs)
        value: Any = MeterReading._meta.get_field("value")
        notes: Any = MeterReading._meta.get_field("notes")
        for meter in self.meters:
            for name, field in (
                ("value", value.formfield(required=False, label=f"Giá trị {meter.name}")),
                ("notes", notes.formfield(label=f"Ghi chú {meter.name}")),
            ):
                field.widget.attrs["class"] = widget_class(field.widget)
                self.fields[f"{name}_{meter.pk}"] = field
            self.fields[f"value_{meter.pk}"].widget.attrs["inputmode"] = "decimal"

    def rows(self) -> Iterator[EntryRow]:
        for meter in self.meters:
            yield EntryRow(meter, self[f"value_{meter.pk}"], self[f"notes_{meter.pk}"])

    def clean(self) -> dict[str, Any]:
        data = super().clean() or self.cleaned_data
        if any(
            name.startswith("value_") and name not in self.fields and str(value).strip()
            for name, value in self.data.items()
        ):
            raise ValidationError(
                "Có thông số vừa bị tắt hoặc xoá nên không còn ở dưới đây. Chưa ghi giá trị nào; "
                "kiểm lại rồi lưu."
            )
        given = False
        for meter in self.meters:
            name = f"value_{meter.pk}"
            given = given or data.get(name) is not None or name in self.errors
            if data.get(f"notes_{meter.pk}") and data.get(name) is None and name not in self.errors:
                self.add_error(name, "Có ghi chú nhưng thiếu giá trị.")
                given = True
        if not given:
            raise ValidationError("Nhập giá trị cho ít nhất một thông số.")
        return data

    def save(self) -> list[MeterReading]:
        """Ghi tất cả hoặc không ghi gì. Lỗi thì gắn vào ô của thông số rồi ném lại."""
        data = self.cleaned_data
        chosen = [meter for meter in self.meters if data[f"value_{meter.pk}"] is not None]
        readings = []
        with transaction.atomic():
            lock_meters(meter.pk for meter in chosen)
            for meter in chosen:
                name = f"value_{meter.pk}"
                try:
                    reading = record_reading(
                        meter,
                        value=data[name],
                        read_at=data["read_at"],
                        notes=data[f"notes_{meter.pk}"],
                        by=self.user,
                    )
                except ValidationError as error:
                    self.add_error(name, error.messages)
                    raise
                readings.append(reading)
        return readings
