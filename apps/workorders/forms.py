from __future__ import annotations

from typing import Any

from django import forms
from django.core.validators import FileExtensionValidator
from django.db.models import Q

from apps.accounts.models import Employee
from apps.assets.fields import (
    ScopedModelMultipleChoiceField,
    replace_visible,
)
from apps.assets.models import Asset
from apps.core.chatter.files import validate_upload
from apps.core.forms import moment_input
from apps.core.lists.lookups import LookupSelect, LookupSelectMultiple

from .downtime import REQUIRED
from .field_locks import locked_fields
from .form_base import DATE_PAIRS, BaseWorkOrderForm
from .models import WorkOrder
from .services import create_work_order
from .statuses import Status

IMAGE_TYPES = ("png", "jpg", "jpeg", "webp", "gif")
FORM_ID = "order-form"


class WorkOrderDraftForm(BaseWorkOrderForm):
    """Các trường của phiếu nháp: màn hình thêm phiếu và nhập CSV."""

    class Meta:
        model = WorkOrder
        fields = (
            "name",
            "asset",
            "maintenance_type",
            "priority",
            "error_type",
            "error_level",
            "work_order_type",
            "downtime_type",
            "project",
            "assignee",
            "approver",
            "supplier",
            "planned_start",
            "planned_end",
            "overview",
            "description",
        )
        widgets = {
            "assignee": LookupSelect("active-employees"),
            "approver": forms.Select(attrs={"data-choices": True}),
            "supplier": LookupSelect("active-partners"),
            "planned_start": moment_input(),
            "planned_end": moment_input(),
        }

    def save(self, commit: bool = True) -> WorkOrder:
        return create_work_order(status=Status.DRAFT, by=self.user, **self.cleaned_data)


class WorkOrderForm(BaseWorkOrderForm):
    """Form sửa phiếu.

    Trường bị khoá ở trạng thái hiện tại bị bỏ khỏi form, nên giá trị gửi lên cho nó không tới được
    phiếu. Khi ghi, `instance` phải là bản đang giữ khoá (`services.lock_work_order`).
    """

    related_assets = ScopedModelMultipleChoiceField(
        Asset.objects.all(),
        label="Tài sản liên quan",
        required=False,
        widget=LookupSelectMultiple("assets"),
    )
    clear_image = forms.BooleanField(label="Bỏ hình đang có", required=False)

    class Meta:
        model = WorkOrder
        fields = (
            "name",
            "asset",
            "related_assets",
            "image",
            "progress",
            "records_downtime",
            "records_breakdown_analysis",
            "project",
            "maintenance_type",
            "priority",
            "error_type",
            "error_level",
            "work_order_type",
            "downtime_type",
            "assignee",
            "approver",
            "supplier",
            "overview",
            "description",
            "planned_start",
            "planned_end",
            "actual_start",
            "actual_end",
            "downtime_from",
            "downtime_to",
            "repair_time",
            "completion_notes",
            "problem",
            "cause",
            "solution",
            "meter_when_done",
            "email_recipients",
        )
        widgets = {
            "image": forms.FileInput(attrs={"accept": ",".join(f".{t}" for t in IMAGE_TYPES)}),
            "assignee": LookupSelect("active-employees"),
            "approver": forms.Select(attrs={"data-choices": True}),
            "supplier": LookupSelect("active-partners"),
            "email_recipients": LookupSelectMultiple("active-employees"),
            **{name: moment_input() for pair in DATE_PAIRS for name in pair[:2]},
        }
        labels = {"repair_time": "Thời gian sửa (giờ)"}
        help_texts = {
            "records_downtime": "Khi đóng phiếu sẽ ghi một dòng lịch sử dừng máy. "
            "Cần đủ hai ngày dừng máy và thời gian sửa.",
        }

    def __init__(self, *args: Any, shown: set[str] | None = None, **kwargs: Any) -> None:
        """`shown`: các ô có trên trang người dùng vừa gửi.

        Trạng thái có thể đã đổi từ lúc họ mở trang; ô vừa mở khoá mà họ chưa từng thấy thì bỏ khỏi
        form, nếu không nó bị hiểu là ô để trống.
        """
        order: WorkOrder = kwargs["instance"]
        initial = {
            "related_assets": list(
                order.related_assets.all().visible_to(kwargs["user"])  # type: ignore[attr-defined]
            )
        }
        kwargs["initial"] = initial | (kwargs.get("initial") or {})
        super().__init__(*args, **kwargs)
        for name in locked_fields(order.status.code) & self.fields.keys():
            del self.fields[name]
        if "image" in self.fields:
            self.fields["image"].validators += [
                FileExtensionValidator(IMAGE_TYPES),
                validate_new_file,
            ]
        if "image" not in self.fields or not order.image:
            del self.fields["clear_image"]
        if "email_recipients" in self.fields:
            chosen = order.email_recipients.values("pk")
            people: Any = self.fields["email_recipients"]
            people.queryset = Employee.objects.filter(Q(active=True) | Q(pk__in=chosen))
        if shown is not None:
            for name in self.fields.keys() - shown:
                del self.fields[name]
        for field in self.fields.values():
            # Ô nhập nằm rải ở các tab, ngoài thẻ <form>, vì tab dòng con có form riêng.
            field.widget.attrs["form"] = FORM_ID

    def clean(self) -> dict[str, Any]:
        data = super().clean()
        if data.get("records_downtime") or (
            "records_downtime" not in self.fields and self.instance.records_downtime
        ):
            for name in REQUIRED:
                if name in self.fields and name not in self.errors and data.get(name) is None:
                    self.add_error(name, "Bắt buộc khi bật tự động liên kết lịch sử dừng máy.")
        if data.get("clear_image") and "image" not in self.changed_data:
            data["image"] = False  # Django hiểu False là xoá giá trị
        return data

    def _save_m2m(self) -> None:
        related = self.cleaned_data.pop("related_assets", None)
        super()._save_m2m()  # type: ignore[misc]
        if related is not None:
            replace_visible(self.instance.related_assets, related, self.user)


def validate_new_file(upload: Any) -> None:
    # Không chọn file mới thì Django đưa lại chính file đang lưu.
    if hasattr(upload, "content_type"):
        validate_upload(upload)
