from __future__ import annotations

from typing import Any

from django.contrib.auth.mixins import PermissionRequiredMixin
from django.urls import reverse
from django.views.generic import DetailView

from apps.assets.mixins import ScopedDetailMixin
from apps.core.lists.definition import find_list

from .models import WorkOrder


class WorkOrderDetailView(
    PermissionRequiredMixin,
    ScopedDetailMixin,
    DetailView,  # type: ignore[type-arg]
):
    """Trang xem phiếu. Phase 4 thay phần giữa bằng form nhiều tab."""

    permission_required = "workorders.view_workorder"
    queryset = WorkOrder.objects.with_costs().select_related(
        "status", "asset", "assignee", "approver", "priority", "maintenance_type", "project"
    )
    template_name = "workorders/detail.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        definition = find_list("work-orders")
        assert definition is not None  # noqa: S101
        return super().get_context_data(
            back_url=reverse("core:list", args=["work-orders"]),
            tone=definition.tone(self.object),
            **kwargs,
        )
