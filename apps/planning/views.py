from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpRequest, HttpResponse, QueryDict
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.core.crud.deletion import ConfirmDeleteMixin
from apps.core.forms import saved
from apps.core.stale import merge_stale, stale_message

from .approval import check_approver, unapprove_plan
from .base_views import PlanPageView
from .detail_context import TABS, detail_context, may_generate
from .edits import PlanEdit
from .forms import PlanCreateForm, PlanForm
from .generation import RunResult, run_time_rules
from .models import MaintenancePlan
from .services import delete_plan

NEEDS_APPROVAL = "Kế hoạch trở về chưa duyệt, phải duyệt lại thì mới sinh phiếu."
STALE = "Kế hoạch vừa được người khác sửa, nên chưa lưu gì."


class PlanCreateView(PlanPageView):
    permission = "planning.add_maintenanceplan"

    def get(self, request: HttpRequest) -> HttpResponse:
        return self.show(PlanCreateForm(user=self.user))

    def post(self, request: HttpRequest) -> HttpResponse:
        form = PlanCreateForm(request.POST, user=self.user)
        plan = saved(form)
        if plan is None:
            return self.show(form)
        messages.success(request, "Đã tạo kế hoạch. Thêm luật để biết khi nào sinh phiếu.")
        return redirect(f"{reverse('planning:detail', args=[plan.pk])}?tab=rules")

    def show(self, form: PlanCreateForm) -> HttpResponse:
        back_url = reverse("core:list", args=["maintenance-plans"])
        return render(self.request, "planning/create.html", {"form": form, "back_url": back_url})


class PlanDetailView(PlanPageView):
    """Trang kế hoạch. POST lưu các ô đang nhập; có `action` thì lưu xong mới làm việc đó."""

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        plan = self.find_plan(pk)
        return self.show(plan, self.make_form(plan), request.GET.get("tab", ""))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        action, tab = request.POST.get("action", "save"), request.POST.get("tab", "")
        plan = self.find_plan(pk)
        if action == "delete":
            return redirect("planning:delete", pk)
        if self.make_form(plan) is not None:
            form, problems = self.save(pk)
            if form is not None:
                return self.show(self.find_plan(pk), form, tab, problems)
        elif action == "save":
            raise PermissionDenied
        if action == "approve":
            check_approver(self.user)
            return redirect("planning:approve", pk)
        if action in {"unapprove", "generate"}:
            try:
                getattr(self, action)(self.find_plan(pk))
            except ValidationError as error:
                messages.error(request, " ".join(error.messages))
        url = reverse("planning:detail", args=[pk])
        return redirect(f"{url}?tab={tab}" if tab in TABS else url)

    def save(self, pk: int) -> tuple[Any, list[str]]:
        """Trả (form, lý do) khi chưa lưu được; form None là đã lưu."""
        with transaction.atomic():
            plan = self.lock_plan(pk)
            data: QueryDict = self.request.POST
            clashes: list[str] = []
            if stale := data.get("version") != plan.updated_at.isoformat():
                data, clashes = merge_stale(data, self.make_form(plan))
            form = self.make_form(plan, data)
            edit = PlanEdit(plan, form)
            valid = form.is_valid()
            if stale and form.has_changed():
                return form, [stale_message(STALE, form, clashes)]
            if not valid:
                return form, []
            revoked = edit.save()
        if form.has_changed():
            messages.success(self.request, "Đã lưu kế hoạch.")
        if revoked:
            messages.error(self.request, NEEDS_APPROVAL)
        return None, []

    def unapprove(self, plan: MaintenancePlan) -> None:
        unapprove_plan(plan, by=self.user)
        messages.success(self.request, "Đã huỷ duyệt. Các phiếu đã sinh giữ nguyên.")

    def generate(self, plan: MaintenancePlan) -> None:
        if not may_generate(self.user):
            raise PermissionDenied
        if not plan.approved:
            raise ValidationError("Kế hoạch chưa được duyệt nên không sinh phiếu.")
        result = run_time_rules(timezone.now(), plan=plan)
        if not result.created and not result.failures:
            reason = " ".join(result.reasons) or "Kế hoạch không có luật thời gian nào đang bật."
            messages.success(self.request, f"Chưa có phiếu nào tới lượt. {reason}")
        report(self.request, result)

    def make_form(self, plan: MaintenancePlan, data: Any = None) -> Any:
        """None khi người xem không có quyền sửa kế hoạch."""
        if not self.user.has_perm("planning.change_maintenanceplan"):
            return None
        form: Any = PlanForm(data, instance=plan, user=self.user)
        form.version = plan.updated_at.isoformat()
        return form

    def show(
        self, plan: MaintenancePlan, form: Any, tab: str, problems: list[str] | None = None
    ) -> HttpResponse:
        context = detail_context(plan, form, self.user, tab, problems or [])
        return render(self.request, "planning/detail.html", context)


def report(request: HttpRequest, result: RunResult) -> None:
    if result.created:
        codes = ", ".join(order.code for order in result.created)
        messages.success(request, f"Đã sinh {len(result.created)} phiếu: {codes}.")
    for failure in result.failures:
        messages.error(request, f"Không sinh được phiếu. {failure}")


class PlanDeleteView(ConfirmDeleteMixin, PlanPageView):
    permission = "planning.delete_maintenanceplan"
    noun = "kế hoạch"

    def find(self, pk: int) -> MaintenancePlan:
        return self.find_plan(pk)

    def remove(self, item: MaintenancePlan) -> None:
        delete_plan(item, by=self.user)

    def back_url(self, item: MaintenancePlan) -> str:
        return reverse("planning:detail", args=[item.pk])

    def done_url(self, item: MaintenancePlan) -> str:
        return reverse("core:list", args=["maintenance-plans"])
