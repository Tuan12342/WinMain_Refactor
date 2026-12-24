from __future__ import annotations

from typing import Any

from django import forms
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.core.forms import AuditedModelForm
from apps.core.lists.lookups import LookupSelect

from .fields import ScopedModelChoiceField
from .models import Asset, AssetCategory, Site
from .services import create_asset, create_category


class CategoryChoiceField(forms.ModelChoiceField):  # type: ignore[type-arg]
    def label_from_instance(self, obj: Any) -> str:
        return str(obj.indented_name)


class AssetCategoryForm(AuditedModelForm):
    """Mục cha chỉ chọn lúc tạo: đổi cha là đổi lớp của mọi tài sản bên dưới."""

    parent = CategoryChoiceField(AssetCategory.objects.all(), label="Danh mục cha")

    field_order = ("parent", "name")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            del self.fields["parent"]

    def clean(self) -> dict[str, Any]:
        if self.instance.pk and self.instance.is_root():
            raise ValidationError("Ba danh mục gốc là của hệ thống, không sửa được.")
        return super().clean() or self.cleaned_data

    def save(self, commit: bool = True) -> Any:
        if self.instance.pk:
            # Chỉ ghi tên: ghi cả dòng sẽ đè số mục con vừa đổi ở phiên khác.
            self.instance.updated_by = self.user
            self.instance.save(update_fields=["name", "updated_by", "updated_at"])
            return self.instance
        data = self.cleaned_data
        return create_category(parent=data["parent"], name=data["name"], by=self.user)


class SiteForm(AuditedModelForm):
    root = ScopedModelChoiceField(
        Asset.objects.all(),
        label="Tài sản gốc",
        required=False,
        empty_label="Chưa có",
        widget=LookupSelect("assets"),
        help_text="Người của Site thấy tài sản này và mọi tài sản bên dưới. "
        "Chưa có gốc thì không cho thêm quyền xem gì.",
    )

    class Meta:
        model = Site
        fields = ("name", "root", "users")
        widgets = {"users": forms.CheckboxSelectMultiple}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        users: Any = self.fields["users"]
        users.queryset = User.objects.order_by("last_name", "first_name", "username")
        if self.instance.is_system:
            del self.fields["name"], self.fields["root"]


class AssetImportForm(AuditedModelForm):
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
            "in_service_date",
            "warranty_start",
            "warranty_end",
            "note",
        )

    def save(self, commit: bool = True) -> Asset:
        return create_asset(by=self.user, **self.cleaned_data)
