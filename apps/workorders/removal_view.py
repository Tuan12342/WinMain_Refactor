from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponseBase
from django.shortcuts import get_object_or_404
from django.urls import reverse

from apps.core.crud.deletion import ConfirmDeleteMixin
from apps.core.scope import Scope

from .models import WorkOrder
from .removal import delete_work_order


class WorkOrderDeleteView(ConfirmDeleteMixin):
    scope = Scope.SITE
    noun = "phiếu"
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perms({"workorders.view_workorder", "workorders.delete_workorder"}):
            raise PermissionDenied
        self.user = request.user
        return super().dispatch(request, *args, **kwargs)

    def find(self, pk: int) -> WorkOrder:
        return get_object_or_404(WorkOrder.objects.visible_to(self.user), pk=pk)

    def remove(self, item: WorkOrder) -> None:
        delete_work_order(item, by=self.user)

    def back_url(self, item: WorkOrder) -> str:
        return reverse("workorders:detail", args=[item.pk])

    def done_url(self, item: WorkOrder) -> str:
        return reverse("core:list", args=["work-orders"])
