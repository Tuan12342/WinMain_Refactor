from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import Q

from apps.accounts.models import Employee
from apps.assets.fields import ScopedModelChoiceField, ScopedModelMultipleChoiceField
from apps.assets.models import Asset
from apps.core.chatter.files import ALLOWED, validate_upload
from apps.core.forms import ActiveChoicesForm, moment_input
from apps.core.lists.lookups import LookupSelect, LookupSelectMultiple
from apps.workorders.form_base import RelatedAssetsMixin, check_date_pairs

from .actions import can_resolve
from .models import RepairRequest, RepairRequestPart
from .services import create_request
from .states import is_locked

FORM_ID = "request-form"
MAX_FILES = 10
RESOLVER_FIELDS = ("assignee", "planned_start", "planned_end", "guidance", "treatment_notes")
"""Phần của người giải quyết; người gửi chỉ đọc (FR-022)."""
WIDGETS = {
    "arising_at": moment_input(),
    "detected_by": LookupSelect("active-employees"),
}


class FilesInput(forms.FileInput):
    allow_multiple_selected = True


class FilesField(forms.FileField):
    """Nhiều file trong một ô. Mỗi file được kiểm như khi đính kèm ở khối trao đổi."""

    def clean(self, data: Any, initial: Any = None) -> list[Any]:
        uploads = [super(FilesField, self).clean(item, initial) for item in data or []]
        if len(uploads) > MAX_FILES:
            raise forms.ValidationError(f"Chỉ gửi kèm được {MAX_FILES} file mỗi lần.")
        return uploads


class RepairRequestDraftForm(ActiveChoicesForm):
    """Phần người gửi phải nhập: màn hình gửi yêu cầu và nhập CSV."""

    asset = ScopedModelChoiceField(
        Asset.objects.all(), label="Tài sản", widget=LookupSelect("assets")
    )

    class Meta:
        model = RepairRequest
        fields = (
            "asset",
            "name",
            "detail",
            "error_type",
            "arising_at",
            "detected_by",
            "priority",
        )
        widgets = WIDGETS

    def save(self, commit: bool = True) -> RepairRequest:
        return create_request(by=self.user, **self.cleaned_data)


class RepairRequestCreateForm(RepairRequestDraftForm):
    attachments = FilesField(
        label="Ảnh, tài liệu",
        required=False,
        max_length=255,
        validators=[validate_upload],
        # Có kiểu ảnh thì điện thoại mới cho chụp ngay; chỉ JPEG và PNG để iPhone tự đổi từ HEIC.
        widget=FilesInput(attrs={"accept": ",".join(("image/jpeg", "image/png", *ALLOWED))}),
        help_text=f"Tối đa {MAX_FILES} file. Trên điện thoại có thể chụp ngay.",
    )

    def save(self, commit: bool = True) -> RepairRequest:
        # File thuộc khối trao đổi, view ghi sau khi có yêu cầu.
        self.uploads = self.cleaned_data.pop("attachments")
        return super().save(commit)


class RepairRequestForm(RelatedAssetsMixin, ActiveChoicesForm):
    """Form sửa. Ô bị khoá hoặc không thuộc phần của người dùng thì bị bỏ khỏi form."""

    asset = ScopedModelChoiceField(
        Asset.objects.all(), label="Tài sản", widget=LookupSelect("assets")
    )
    related_assets = ScopedModelMultipleChoiceField(
        Asset.objects.all(),
        label="Tài sản liên quan",
        required=False,
        widget=LookupSelectMultiple("assets"),
    )

    class Meta:
        model = RepairRequest
        fields = (
            "name",
            "asset",
            "related_assets",
            "code",
            "arising_at",
            "detected_by",
            "error_type",
            "priority",
            "detail",
            "downtime_from",
            "downtime_to",
            "email_recipients",
            *RESOLVER_FIELDS,
        )
        widgets = WIDGETS | {
            "assignee": LookupSelect("active-employees"),
            "email_recipients": LookupSelectMultiple("active-employees"),
            **{
                name: moment_input()
                for name in ("downtime_from", "downtime_to", "planned_start", "planned_end")
            },
        }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        req: RepairRequest = self.instance
        resolves = can_resolve(self.user)
        for name in list(self.fields):
            if is_locked(name, req.state) or (name in RESOLVER_FIELDS and not resolves):
                del self.fields[name]
        if "email_recipients" in self.fields:
            chosen = req.email_recipients.values("pk")
            people: Any = self.fields["email_recipients"]
            people.queryset = Employee.objects.filter(Q(active=True) | Q(pk__in=chosen))
        for field in self.fields.values():
            # Ô nhập nằm ngoài thẻ <form>, vì bảng vật tư ở giữa trang có form riêng.
            field.widget.attrs["form"] = FORM_ID

    def clean(self) -> dict[str, Any]:
        data = super().clean() or self.cleaned_data
        check_date_pairs(self, data)
        return data


class RequestPartForm(ActiveChoicesForm):
    class Meta:
        model = RepairRequestPart
        fields = ("part", "quantity", "price", "uom")
        widgets = {"part": LookupSelect("parts")}
