"""Form của các thao tác riêng trên tài sản: đổi vị trí, chọn người dùng, chọn BOM, tải ảnh.

Không dùng ModelForm: `save()` của nó ghi cả dòng tài sản, đè lên đường dẫn trong cây.
"""

from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import Employee
from apps.catalogs.models import Bom
from apps.core.forms import StyledFormMixin, moment_input
from apps.core.lists.lookups import LookupSelect, LookupSelectMultiple

from .fields import ScopedModelChoiceField
from .images import CONTENT_TYPES
from .models import Asset, LocationCode


class RelocateForm(StyledFormMixin):
    target = ScopedModelChoiceField(
        Asset.objects.all(), label="Vị trí đích", widget=LookupSelect("assets")
    )
    location_code = forms.ModelChoiceField(
        LocationCode.objects.none(),
        label="Mã vị trí mới",
        required=False,
        widget=LookupSelect("location-codes"),
    )
    moved_at = forms.DateTimeField(label="Ngày thay đổi vị trí", widget=moment_input())
    responsible = forms.ModelChoiceField(
        Employee.objects.filter(active=True),
        label="Chịu trách nhiệm",
        required=False,
        widget=LookupSelect("active-employees"),
    )
    reason = forms.CharField(
        label="Lý do thay đổi vị trí", required=False, max_length=5000, widget=forms.Textarea
    )

    def __init__(self, asset: Asset, user: Any, data: Any = None) -> None:
        initial = {"moved_at": timezone.now(), "location_code": asset.location_code_id}
        # Trên trang còn form tài sản với các ô cùng tên, nên id của ô phải có tiền tố.
        super().__init__(data, initial=initial, auto_id="move_%s")
        target: Any = self.fields["target"]
        target.scope_to(user)
        codes: Any = self.fields["location_code"]
        codes.queryset = LocationCode.objects.filter(Q(active=True) | Q(pk=asset.location_code_id))

    def clean_moved_at(self) -> Any:
        moved_at = self.cleaned_data["moved_at"]
        if moved_at > timezone.now():
            raise forms.ValidationError("Ngày thay đổi không được ở tương lai.")
        return moved_at


class EmployeesForm(StyledFormMixin):
    employees = forms.ModelMultipleChoiceField(
        Employee.objects.none(),
        label="Người dùng",
        required=False,
        widget=LookupSelectMultiple("active-employees"),
    )

    def __init__(self, asset: Asset, data: Any = None) -> None:
        super().__init__(data, initial={"employees": asset.employees.all()}, auto_id="staff_%s")
        people: Any = self.fields["employees"]
        chosen = asset.employees.values("pk")
        people.queryset = Employee.objects.filter(Q(active=True) | Q(pk__in=chosen))


class BomForm(StyledFormMixin):
    boms = forms.ModelMultipleChoiceField(
        Bom.objects.none(),
        label="BOM",
        required=False,
        widget=forms.SelectMultiple(attrs={"data-choices": True}),
    )

    def __init__(self, asset: Asset, data: Any = None) -> None:
        super().__init__(data, initial={"boms": asset.boms.all()}, auto_id="bom_%s")
        boms: Any = self.fields["boms"]
        # BOM đã ngừng dùng mà tài sản đang có thì vẫn giữ được.
        boms.queryset = Bom.objects.filter(Q(active=True) | Q(pk__in=asset.boms.values("pk")))


class ImageForm(StyledFormMixin):
    """Nội dung ảnh được kiểm ở `images.clean_image`."""

    file = forms.FileField(
        label="Chọn ảnh", widget=forms.FileInput(attrs={"accept": ",".join(CONTENT_TYPES.values())})
    )

    def __init__(self, slot: int, data: Any = None, files: Any = None) -> None:
        super().__init__(data, files, auto_id=f"image_{slot}_%s")
