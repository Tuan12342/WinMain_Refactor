"""Form lọc của từng báo cáo. Dữ liệu đến từ URL, nên mọi ô chọn đều lọc theo Site người xem."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django import forms
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.accounts.models import Employee
from apps.assets.fields import CategoryChoiceField, ScopedModelChoiceField
from apps.assets.models import Asset, AssetCategory, AssetClass
from apps.catalogs.models import MaintenanceType, WorkOrderStatus
from apps.core.forms import StyledFormMixin, day_input
from apps.core.lists.lookups import LookupSelect
from apps.workorders.statuses import FINISHED

ALL_IF_EMPTY = "Để trống là lấy tất cả."
WRONG_CHOICE = "Mục đã chọn không còn hoặc không thuộc Site của bạn. Chọn lại."


def picker() -> forms.SelectMultiple:
    return forms.SelectMultiple(attrs={"data-choices": ""})


class ReportForm(StyledFormMixin):
    def __init__(self, *args: Any, user: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.user = user
        for field in self.fields.values():
            if hasattr(field, "scope_to"):
                field.scope_to(user)

    def summary(self) -> list[tuple[str, str]]:
        """Các điều kiện đã nhập, in ở đầu báo cáo và ghi vào nhật ký xuất file."""
        lines = []
        for name, field in self.fields.items():
            value = self.cleaned_data.get(name)
            # Không so `in (None, "", False)`: số 0 cũng bằng False.
            if value is None or value is False or value == "":
                continue
            if isinstance(value, QuerySet) and not value:
                continue
            lines.append((str(field.label), describe(field, value)))
        return lines


def describe(field: Any, value: Any) -> str:
    if value is True:
        return "Có"
    if isinstance(value, QuerySet):
        if value.count() == field.queryset.count():
            return "Tất cả"
        return ", ".join(str(item) for item in value)
    if isinstance(field, forms.DateField):
        return f"{value:%d-%m-%Y}"
    return str(value)


class OrderReportForm(ReportForm):
    """Bộ lọc chung của M3, M4, M5; mỗi mẫu cho chọn những trạng thái khác nhau."""

    statuses = Q()
    """Điều kiện trên bảng trạng thái."""
    status_required = True

    date_from = forms.DateField(label="Từ ngày", widget=day_input())
    date_to = forms.DateField(label="Đến ngày", widget=day_input())
    status = forms.ModelMultipleChoiceField(
        label="Trạng thái", queryset=WorkOrderStatus.objects.none(), widget=picker()
    )
    asset = ScopedModelChoiceField(
        label="Tài sản",
        queryset=Asset.objects.all(),
        required=False,
        empty_label="Tất cả",
        widget=LookupSelect("assets"),
        help_text="Gồm cả mọi tài sản nằm bên dưới.",
        error_messages={"invalid_choice": WRONG_CHOICE},
    )
    assignee = forms.ModelChoiceField(
        label="Người giải quyết",
        queryset=Employee.objects.all(),
        required=False,
        empty_label="Tất cả",
        widget=LookupSelect("employees"),
        error_messages={"invalid_choice": WRONG_CHOICE},
    )
    maintenance_type = forms.ModelMultipleChoiceField(
        label="Loại bảo trì",
        queryset=MaintenanceType.objects.all(),
        required=False,
        widget=picker(),
        help_text=ALL_IF_EMPTY,
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        status: Any = self.fields["status"]
        status.required = self.status_required
        status.queryset = WorkOrderStatus.objects.filter(self.statuses)
        today = timezone.localdate()
        first = today.replace(day=1)
        self.fields["date_from"].initial = first
        self.fields["date_to"].initial = (first + timedelta(days=32)).replace(day=1) - timedelta(1)
        if self.status_required:
            status.initial = status.queryset
        else:
            status.help_text = ALL_IF_EMPTY

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        start, end = data.get("date_from"), data.get("date_to")
        if start and end and end < start:
            self.add_error("date_to", "Đến ngày phải bằng hoặc sau từ ngày.")
        return data


class UnfinishedForm(OrderReportForm):
    statuses = ~Q(code__in=FINISHED)


class AllOrdersForm(OrderReportForm):
    status_required = False


class FinishedForm(OrderReportForm):
    statuses = Q(code__in=FINISHED)


class LifetimeForm(ReportForm):
    root = ScopedModelChoiceField(
        label="Khoa/phòng",
        queryset=Asset.objects.all(),
        widget=LookupSelect("assets"),
        help_text="Tài sản cha: báo cáo gồm mọi thiết bị, công cụ nằm bên dưới.",
        error_messages={"invalid_choice": WRONG_CHOICE},
    )
    category = CategoryChoiceField(
        label="Loại",
        queryset=AssetCategory.objects.exclude(sys_code=AssetClass.LOCATION).order_by("path"),
        required=False,
        empty_label="Tất cả",
        help_text="Gồm cả các loại con.",
    )
    years_from = forms.IntegerField(
        label="Tuổi thọ từ (năm)", required=False, min_value=0, max_value=200
    )
    years_to = forms.IntegerField(
        label="Tuổi thọ đến (năm)", required=False, min_value=0, max_value=200
    )
    with_undated = forms.BooleanField(
        label="Gồm cả tài sản chưa có ngày sản xuất",
        required=False,
        help_text="Chỉ có tác dụng khi lọc theo tuổi thọ.",
    )

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        low, high = data.get("years_from"), data.get("years_to")
        if low is not None and high is not None and high < low:
            self.add_error("years_to", "Tuổi thọ đến phải bằng hoặc lớn hơn tuổi thọ từ.")
        return data
