"""Form của tài sản: thêm, nhập CSV, sửa."""

from __future__ import annotations

from typing import Any

from apps.core.forms import ActiveChoicesForm, day_input
from apps.core.lists.lookups import LookupSelect

from .fields import CategoryChoiceField, ScopedModelChoiceField, WholeDaysField
from .models import Asset, AssetCategory
from .services import create_asset, update_asset

FORM_ID = "asset-form"
DATES = (
    "purchase_date",
    "manufactured_date",
    "in_service_date",
    "warranty_start",
    "warranty_end",
)
WHOLE_DAYS = {"service_life_days": WholeDaysField}
LOOKUPS = {
    "managing_department": LookupSelect("departments"),
    "location_code": LookupSelect("location-codes"),
    "manufacturer": LookupSelect("active-partners"),
    "supplier": LookupSelect("active-partners"),
    "partner": LookupSelect("active-partners"),
}


class WarrantyDatesMixin(ActiveChoicesForm):
    def clean(self) -> dict[str, Any]:
        data = super().clean() or self.cleaned_data
        start, end = data.get("warranty_start"), data.get("warranty_end")
        if start and end and end < start:
            self.add_error("warranty_end", "Ngày hết hạn phải sau ngày bắt đầu bảo hành.")
        return data


class AssetImportForm(WarrantyDatesMixin):
    """Một dòng của file CSV tài sản."""

    parent = ScopedModelChoiceField(Asset.objects.all(), label="Tài sản cha", required=False)

    class Meta:
        model = Asset
        fields = (
            "name",
            "code",
            "extra_code",
            "category",
            "placement",
            "status",
            "importance",
            "serial",
            "model_name",
            "origin",
            "barcode",
            "managing_department",
            "location_code",
            "manufacturer",
            "supplier",
            "partner",
            "purchase_date",
            "manufactured_date",
            "in_service_date",
            "service_life_days",
            "warranty_start",
            "warranty_end",
            "note",
        )
        field_classes = WHOLE_DAYS

    def save(self, commit: bool = True) -> Asset:
        return create_asset(by=self.user, **self.cleaned_data)


class AssetCreateForm(AssetImportForm):
    """Màn hình thêm tài sản. Đây là chỗ duy nhất nhập được tài sản cha (FR-014)."""

    parent = ScopedModelChoiceField(
        Asset.objects.all(),
        label="Tài sản cha",
        required=False,
        widget=LookupSelect("assets"),
        help_text="Tạo xong thì chỉ đổi được bằng nút “Đổi vị trí”.",
    )
    category = CategoryChoiceField(AssetCategory.objects.order_by("path"), label="Loại")

    field_order = ("name", "parent", "code", "extra_code", "category")

    class Meta(AssetImportForm.Meta):
        widgets = {**LOOKUPS, **{name: day_input() for name in DATES}}


class AssetForm(WarrantyDatesMixin):
    """Form sửa. Không có ô tài sản cha, nên giá trị gửi lên cho nó bị bỏ qua."""

    category = CategoryChoiceField(AssetCategory.objects.order_by("path"), label="Loại")

    class Meta:
        model = Asset
        fields = (
            "name",
            "code",
            "extra_code",
            "category",
            "placement",
            "status",
            "importance",
            "serial",
            "model_name",
            "origin",
            "barcode",
            "managing_department",
            "location_code",
            "aisle",
            "row",
            "bin",
            "description",
            "note",
            "manufactured_date",
            "purchase_date",
            "in_service_date",
            "service_life_days",
            "depreciation_years",
            "calibration_cycle",
            "warranty_start",
            "warranty_end",
            "manufacturer",
            "supplier",
            "partner",
        )
        field_classes = WHOLE_DAYS
        widgets = {**LOOKUPS, **{name: day_input() for name in DATES}}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            # Ô nhập nằm rải ở các tab, ngoài thẻ <form>, vì vài tab có form riêng.
            field.widget.attrs["form"] = FORM_ID

    def save(self, commit: bool = True) -> Asset:
        return update_asset(
            self.instance,
            by=self.user,
            **{name: self.cleaned_data[name] for name in self.changed_data},
        )
