from __future__ import annotations

from apps.core.forms import ActiveChoicesForm, moment_input
from apps.core.lists.lookups import LookupSelect

from .models import WorkOrderCost, WorkOrderPart, WorkOrderTask


class TaskLineForm(ActiveChoicesForm):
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


class PartLineForm(ActiveChoicesForm):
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


class CostLineForm(ActiveChoicesForm):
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
