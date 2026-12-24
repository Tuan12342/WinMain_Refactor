"""Phần chung của form kế hoạch và form luật."""

from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import Q

from apps.catalogs.models import Task, TaskGroup
from apps.core.lists.lookups import LookupSelect, LookupSelectMultiple
from apps.workorders.form_base import BaseWorkOrderForm

CONTENT = (
    "assignee",
    "approver",
    "work_order_type",
    "priority",
    "error_type",
    "project",
    "completion_days",
    "overview",
    "description",
    "tasks",
    "task_groups",
)
"""Các ô chép sang phiếu, có ở cả kế hoạch và luật."""
CONTENT_WIDGETS: dict[str, Any] = {
    "assignee": LookupSelect("active-employees"),
    "approver": forms.Select(attrs={"data-choices": True}),
    "tasks": LookupSelectMultiple("tasks"),
    "task_groups": forms.SelectMultiple(attrs={"data-choices": True}),
}


class ContentForm(BaseWorkOrderForm):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.keep_chosen("tasks", Task)
        self.keep_chosen("task_groups", TaskGroup)

    def keep_chosen(self, name: str, model: Any) -> None:
        """Mục đã ngừng dùng chỉ còn chọn được nếu bản ghi đang có nó."""
        chosen = getattr(self.instance, name).values("pk") if self.instance.pk else []
        field: Any = self.fields[name]
        field.queryset = model.objects.filter(Q(active=True) | Q(pk__in=chosen))
