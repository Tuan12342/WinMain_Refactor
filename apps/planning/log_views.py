"""Xem một dòng nhật ký sinh phiếu và thử lại khi nó bị lỗi."""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.core.scope import Scope
from apps.workorders.models import WorkOrder

from .detail_context import may_generate
from .generation import SWITCHED_OFF, generation_enabled, run_time_rules
from .log_models import MAX_ATTEMPTS
from .models import GenerationLog
from .triggers import retry


class LogView(View):
    """Quản trị xem được nhật ký dù không có quyền xem kế hoạch."""

    scope = Scope.SITE
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm("planning.view_generationlog"):
            raise PermissionDenied
        self.user = request.user
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        log, user = self.find(pk), self.user
        orders = WorkOrder.objects.visible_to(user).filter(pk=log.work_order_id or 0)
        context = {
            "log": log,
            "order": orders.first() if user.has_perm("workorders.view_workorder") else None,
            "shows_plan": user.has_perm("planning.view_maintenanceplan"),
            "can_retry": log.result == log.Result.FAILED and may_generate(user),
            # Luật thời gian còn hiệu lực thì lượt nào cũng thử lại, không giới hạn số lần.
            "is_exhausted": log.kind != log.Kind.TIME and log.attempts >= MAX_ATTEMPTS,
            "back_url": reverse("core:list", args=["generation-logs"]),
        }
        return render(request, "planning/log.html", context)

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        log = self.find(pk)
        if not may_generate(self.user):
            raise PermissionDenied
        if not generation_enabled():
            messages.error(request, SWITCHED_OFF)
            return redirect("planning:log", pk)
        if log.kind == log.Kind.TIME:
            run_time_rules(timezone.now(), plan=log.plan)
        else:
            retry(log.pk)
        log = self.find(pk)
        if log.result == log.Result.FAILED:
            messages.error(request, f"Vẫn chưa sinh được phiếu. {log.reason}")
        else:
            messages.success(request, f"{log.result_label}. {log.reason}".strip())
        return redirect("planning:log", pk)

    def find(self, pk: int) -> GenerationLog:
        logs = GenerationLog.objects.visible_to(self.user).select_related("plan")
        return get_object_or_404(logs, pk=pk)
