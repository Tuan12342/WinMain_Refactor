"""Trang xem trước rồi duyệt kế hoạch."""

from __future__ import annotations

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from .approval import APPROVE, approve_plan, preview_approval
from .base_views import PlanPageView
from .detail_context import rule_tables
from .generation import SWITCHED_OFF, generation_enabled
from .models import MaintenancePlan
from .views import report


class PlanApproveView(PlanPageView):
    """Hiện số phiếu sẽ sinh ngay và kỳ kế tiếp của từng luật; xác nhận thì duyệt và sinh."""

    permission = APPROVE

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        plan = self.find_plan(pk)
        return redirect("planning:detail", pk) if plan.approved else self.show(plan)

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        plan = self.find_plan(pk)
        try:
            result = approve_plan(
                plan, by=self.user, now=timezone.now(), version=request.POST.get("version", "")
            )
        except ValidationError as error:
            return self.show(self.find_plan(pk), " ".join(error.messages))
        messages.success(request, "Đã duyệt kế hoạch.")
        report(request, result)
        return redirect(self.back_url(plan))

    def show(self, plan: MaintenancePlan, error: str = "") -> HttpResponse:
        enabled = generation_enabled()
        forecasts = preview_approval(plan, timezone.now())
        time_rows, *others = (table["rows"] for table in rule_tables(plan, self.user))
        row_of = {row.rule.pk: row for row in time_rows}
        instant = [row for rows in others for row in rows if row.rule.active]
        context = {
            "plan": plan,
            "error": error,
            "version": plan.updated_at.isoformat(),
            "forecasts": [(row_of[item.rule.pk], item) for item in forecasts],
            "instant_rows": instant,
            "has_rules": bool(forecasts or instant),
            "order_count": sum(item.due is not None for item in forecasts) if enabled else 0,
            "switched_off": "" if enabled else SWITCHED_OFF,
            "back_url": self.back_url(plan),
        }
        status = 409 if error else 200
        return render(self.request, "planning/approve.html", context, status=status)

    def back_url(self, plan: MaintenancePlan) -> str:
        return f"{reverse('planning:detail', args=[plan.pk])}?tab=rules"
