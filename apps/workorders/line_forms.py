from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import Q

from apps.core.forms import AuditedModelForm
from apps.core.lists.lookups import LookupSelect

from .form_base import has_active, moment_input
from .models import WorkOrderCost, WorkOrderPart, WorkOrderTask


class LineForm(AuditedModelForm):
    """Form một dòng con. Danh mục đã ngừng dùng chỉ còn chọn được nếu dòng đang dùng nó."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field, forms.ModelChoiceField) and has_active(field.queryset):
                current = getattr(self.instance, f"{name}_id", None)
                queryset: Any = field.queryset
                field.queryset = queryset.filter(Q(active=True) | Q(pk=current))


class TaskLineForm(LineForm):
    class Meta:
        model = WorkOrderTask
        fields = (
            "task",
            "assignee",
            "method",
            "estimate_hours",
            "actual_hours",
            "description",
            "expected_results",
            "done",
        )
        widgets = {"task": LookupSelect("tasks"), "assignee": LookupSelect("active-employees")}
        labels = {
            "estimate_hours": "Thời gian dự kiến (giờ)",
            "actual_hours": "Thời gian thực tế (giờ)",
        }


class PartLineForm(LineForm):
    class Meta:
        model = WorkOrderPart
        fields = (
            "part",
            "quantity",
            "actual_quantity",
            "price",
            "uom",
            "usage",
            "installed_at",
            "assignee",
            "partner_name",
            "description",
        )
        widgets = {
            "part": LookupSelect("parts"),
            "assignee": LookupSelect("active-employees"),
            "installed_at": moment_input(),
        }


class CostLineForm(LineForm):
    class Meta:
        model = WorkOrderCost
        fields = (
            "name",
            "cost_type",
            "estimated_quantity",
            "estimated_price",
            "actual_quantity",
            "actual_price",
            "description",
        )
