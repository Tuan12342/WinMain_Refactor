"""Bộ lọc của ba danh sách đọc từ dòng con: công việc, vật tư, lịch sử dừng máy."""

from __future__ import annotations

from typing import Any

from django import forms
from django_filters import ChoiceFilter

from apps.accounts.models import Employee
from apps.assets.models import Asset
from apps.catalogs import models as catalogs
from apps.core.lists.filters import ListFilterSet, choice_filter, text_filter

from .models import WorkOrderPart


class OrderLineFilterSet(ListFilterSet):
    """Các trường tìm theo phiếu của dòng."""

    code = text_filter("work_order__code", "Mã phiếu")
    order_name = text_filter("work_order__name", "Tên phiếu")
    asset = choice_filter("work_order__asset", "Tài sản", Asset.objects.all(), lookup="assets")
    status = choice_filter(
        "work_order__status", "Trạng thái", catalogs.WorkOrderStatus.objects.all()
    )
    maintenance_type = choice_filter(
        "work_order__maintenance_type", "Loại bảo trì", catalogs.MaintenanceType.objects.all()
    )
    assignee = choice_filter(
        "assignee", "Người giải quyết", Employee.objects.all(), lookup="employees"
    )


class TaskAnalysisFilterSet(OrderLineFilterSet):
    task = choice_filter("task", "Công việc", catalogs.Task.objects.all(), lookup="tasks")


class PartAnalysisFilterSet(OrderLineFilterSet):
    part = choice_filter("part", "Vật tư", catalogs.Part.objects.all(), lookup="parts")
    usage = ChoiceFilter(
        field_name="usage", label="Tình trạng vật tư", choices=WorkOrderPart.Usage.choices
    )
    partner_name = text_filter("partner_name", "Đối tác")


class DowntimeFilterSet(ListFilterSet):
    """Dòng vô hiệu bị ẩn cho tới khi người xem chọn hiện."""

    code = text_filter("work_order__code", "Mã phiếu")
    order_name = text_filter("work_order__name", "Tên phiếu")
    asset = choice_filter("work_order__asset", "Tài sản", Asset.objects.all(), lookup="assets")
    asset_code = text_filter("work_order__asset__code", "Mã tài sản")
    assignee = choice_filter(
        "assignee", "Người giải quyết", Employee.objects.all(), lookup="employees"
    )
    cause = text_filter("cause", "Nguyên nhân")
    void = ChoiceFilter(
        label="Dòng vô hiệu",
        choices=[("all", "Hiện cả dòng vô hiệu"), ("only", "Chỉ dòng vô hiệu")],
        empty_label="Ẩn dòng vô hiệu",
        method="filter_void",
        widget=forms.Select,
    )

    def filter_void(self, items: Any, name: str, value: str) -> Any:
        return items.filter(is_void=True) if value == "only" else items

    def filter_queryset(self, queryset: Any) -> Any:
        items = super().filter_queryset(queryset)
        return items if self.form.cleaned_data.get("void") else items.filter(is_void=False)
