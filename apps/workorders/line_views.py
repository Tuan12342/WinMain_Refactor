"""Sửa dòng con tại chỗ. Mọi thao tác trả lại nguyên bảng dòng con để HTMX thay."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, render
from django.views import View

from apps.core.chatter.services import log_event, record_changes, snapshot
from apps.core.scope import Scope

from .line_editing import describe, filled_form, make_form, section_or_404
from .lines import make_panel
from .models import WorkOrder
from .services import check_unlocked, lock_work_order, update_tasks_from_groups
from .task_groups import TaskGroupForm

STALE_LINE = "Dòng này vừa được người khác sửa. Bảng dưới đây là dữ liệu mới, hãy sửa lại."


class OrderPartView(View):
    """Phần chung: tìm phiếu trong phạm vi, kiểm quyền."""

    scope = Scope.SITE
    order: WorkOrder
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm("workorders.view_workorder"):
            raise PermissionDenied
        self.user = request.user
        orders = WorkOrder.objects.visible_to(self.user).select_related("status", "asset")
        self.order = get_object_or_404(orders, pk=kwargs.pop("pk"))
        if request.method == "POST" and not self.user.has_perm("workorders.change_workorder"):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def lock(self, name: str) -> None:
        """Giữ khoá phiếu rồi kiểm lại: trạng thái có thể vừa đổi ở phiên khác."""
        try:
            self.order = lock_work_order(self.order.pk, self.user)
        except WorkOrder.DoesNotExist as error:
            raise Http404 from error
        check_unlocked(self.order, name)

    def show(self, key: str, **options: Any) -> HttpResponse:
        extra = {name: options.pop(name, None) for name in ("group_form", "result")}
        panel = make_panel(self.order, key, self.user, **options)
        costs = WorkOrder.objects.with_costs().get(pk=self.order.pk)
        if key == "tasks" and extra["group_form"] is None:
            extra["group_form"] = TaskGroupForm.for_order(self.order, self.user)
        context = {"panel": panel, "order": costs, "swap_costs": True, **extra}
        return render(self.request, "workorders/lines.html", context)


class LineListView(OrderPartView):
    """GET: bảng dòng con, `?edit=new` hoặc `?edit=<id>` thì mở form. POST: thêm dòng."""

    def get(self, request: HttpRequest, section: str) -> HttpResponse:
        found = section_or_404(section)
        wanted = request.GET.get("edit", "")
        if not wanted:
            return self.show(section)
        instance = None
        if wanted != "new":
            if not (wanted.isascii() and wanted.isdigit() and len(wanted) < 19):
                raise Http404
            instance = getattr(self.order, section).filter(pk=wanted).first()
            if instance is None:
                return self.show(section, problem="Dòng này vừa bị xoá ở phiên khác.")
        panel = make_panel(self.order, section, self.user)
        if not panel.can_edit:
            return self.show(section)
        return self.show(section, form=make_form(found, self.user, instance))

    def post(self, request: HttpRequest, section: str) -> HttpResponse:
        found = section_or_404(section)
        if "fill" in request.POST:
            return self.show(section, form=filled_form(found, self.user, None, request.POST))
        form = make_form(found, self.user, None, request.POST)
        try:
            with transaction.atomic():
                self.lock(section)
                form.instance.work_order = self.order
                if not form.is_valid():
                    return self.show(section, form=form)
                line = form.save()
                log_event(self.order, section, found.title, "", describe(found, line), self.user)
        except ValidationError as error:
            return self.show(section, problem=" ".join(error.messages))
        return self.show(section)


class LineView(OrderPartView):
    """POST: sửa dòng; `action=delete` thì xoá dòng."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest, section: str, line: int) -> HttpResponse:
        found = section_or_404(section)
        try:
            with transaction.atomic():
                self.lock(section)
                item = getattr(self.order, section).filter(pk=line).first()
                if item is None:
                    raise ValidationError("Dòng này vừa bị xoá ở phiên khác.")
                if request.POST.get("action") == "delete":
                    old = describe(found, item)
                    item.delete()
                    log_event(self.order, section, found.title, old, "Đã xoá", self.user)
                    return self.show(section)
                if request.POST.get("line_version") != item.updated_at.isoformat():
                    raise ValidationError(STALE_LINE)
                if "fill" in request.POST:
                    form = filled_form(found, self.user, item, request.POST)
                    return self.show(section, form=form)
                old = describe(found, item)
                form = make_form(found, self.user, item, request.POST)
                if not form.is_valid():
                    return self.show(section, form=form)
                new = describe(found, form.save())
                if new != old:
                    log_event(self.order, section, found.title, old, new, self.user)
        except ValidationError as error:
            return self.show(section, problem=" ".join(error.messages))
        return self.show(section)


class TaskGroupView(OrderPartView):
    """Lưu các nhóm công việc đã chọn rồi sinh dòng công việc từ chúng (FR-037)."""

    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        form = TaskGroupForm(self.order, request.POST)
        if not form.is_valid():
            return self.show("tasks", group_form=form)
        try:
            with transaction.atomic():
                self.lock("task_groups")
                before = snapshot(self.order, ["task_groups"])
                self.order.task_groups.set(form.cleaned_data["groups"])
                after = snapshot(self.order, ["task_groups"])
                record_changes(self.order, before, after, self.user)
                added = update_tasks_from_groups(self.order, by=self.user)
        except ValidationError as error:
            return self.show("tasks", problem=" ".join(error.messages))
        result = f"Đã thêm {added} công việc." if added else "Không có công việc nào mới."
        return self.show("tasks", result=result)
