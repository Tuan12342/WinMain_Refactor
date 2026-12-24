from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import Q

from apps.catalogs.models import TaskGroup
from apps.core.forms import StyledFormMixin

from .field_locks import is_locked
from .models import WorkOrder


class TaskGroupForm(StyledFormMixin):
    """Chọn nhóm công việc cho phiếu; bấm nút thì sinh dòng công việc."""

    groups = forms.ModelMultipleChoiceField(
        TaskGroup.objects.none(),
        label="Nhóm công việc",
        required=False,
        widget=forms.SelectMultiple(attrs={"data-choices": True}),
    )

    def __init__(self, order: WorkOrder, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Nhóm đã ngừng dùng mà phiếu đang có thì vẫn giữ được.
        attached = order.task_groups.values("pk")
        groups: Any = self.fields["groups"]
        groups.queryset = TaskGroup.objects.filter(Q(active=True) | Q(pk__in=attached))

    @classmethod
    def for_order(cls, order: WorkOrder, user: Any) -> TaskGroupForm | None:
        """None khi phiếu đang khoá phần này hoặc người xem không được sửa phiếu."""
        if not user.has_perm("workorders.change_workorder") or is_locked(
            "task_groups", order.status.code
        ):
            return None
        return cls(order, initial={"groups": order.task_groups.all()})
