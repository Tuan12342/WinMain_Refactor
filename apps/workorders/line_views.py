"""Dòng con của phiếu: công việc, vật tư, chi phí khác."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, render

from apps.core.chatter.services import record_changes, snapshot
from apps.core.lines.section import LinePanel
from apps.core.lines.views import LineActions, LineListActions, LineOwnerView
from apps.core.scope import Scope

from .lines import SECTIONS, make_panel
from .models import WorkOrder
from .services import check_unlocked, lock_work_order, update_tasks_from_groups
from .task_groups import TaskGroupForm


class OrderPartView(LineOwnerView):
    """Phần chung: tìm phiếu trong phạm vi, kiểm quyền."""

    scope = Scope.SITE
    sections = SECTIONS
    owner: WorkOrder

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm("workorders.view_workorder"):
            raise PermissionDenied
        self.user = request.user
        orders = WorkOrder.objects.visible_to(self.user).select_related("status", "asset")
        self.owner = get_object_or_404(orders, pk=kwargs.pop("pk"))
        if request.method == "POST" and not self.user.has_perm("workorders.change_workorder"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def lock(self, key: str) -> None:
        """Giữ khoá phiếu rồi kiểm lại: trạng thái có thể vừa đổi ở phiên khác."""
        try:
            self.owner = lock_work_order(self.owner.pk, self.user)
        except WorkOrder.DoesNotExist as error:
            raise Http404 from error
        check_unlocked(self.owner, key)

    def make_panel(self, key: str, **options: Any) -> LinePanel:
        return make_panel(self.owner, key, self.user, **options)

    def show(self, key: str, **options: Any) -> HttpResponse:
        extra = {name: options.pop(name, None) for name in ("group_form", "result")}
        panel = self.make_panel(key, **options)
        costs = WorkOrder.objects.with_costs().get(pk=self.owner.pk)
        if key == "tasks" and extra["group_form"] is None:
            extra["group_form"] = TaskGroupForm.for_order(self.owner, self.user)
        context = {"panel": panel, "order": costs, "swapped": True, **extra}
        return render(self.request, "workorders/lines.html", context)


class LineListView(LineListActions, OrderPartView):
    pass


class LineView(LineActions, OrderPartView):
    pass


class TaskGroupView(OrderPartView):
    """Lưu các nhóm công việc đã chọn rồi sinh dòng công việc từ chúng (FR-037)."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        form = TaskGroupForm(self.owner, request.POST)
        if not form.is_valid():
            return self.show("tasks", group_form=form)
        try:
            with transaction.atomic():
                self.lock("task_groups")
                before = snapshot(self.owner, ["task_groups"])
                self.owner.task_groups.set(form.cleaned_data["groups"])
                after = snapshot(self.owner, ["task_groups"])
                record_changes(self.owner, before, after, self.user)
                added = update_tasks_from_groups(self.owner, by=self.user)
        except ValidationError as error:
            return self.show("tasks", problem=" ".join(error.messages))
        result = f"Đã thêm {added} công việc." if added else "Không có công việc nào mới."
        return self.show("tasks", result=result)
