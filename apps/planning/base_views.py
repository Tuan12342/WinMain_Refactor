"""Phần chung của các trang kế hoạch: quyền và tìm bản ghi trong Site."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, HttpResponseBase
from django.shortcuts import get_object_or_404
from django.views import View

from apps.assets.scoping import visible_assets
from apps.core.scope import Scope

from .models import MaintenancePlan
from .rule_forms import RULE_FORMS
from .services import lock_plan


class PlanPageView(View):
    scope = Scope.SITE
    permission = "planning.view_maintenanceplan"
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perms({"planning.view_maintenanceplan", self.permission}):
            raise PermissionDenied
        self.user = request.user
        return super().dispatch(request, *args, **kwargs)

    def find_plan(self, pk: int) -> MaintenancePlan:
        plans = MaintenancePlan.objects.visible_to(self.user).select_related(
            "asset", "assignee", "approver", "project", "priority", "error_type", "work_order_type"
        )
        return get_object_or_404(plans, pk=pk)

    def lock_plan(self, pk: int) -> MaintenancePlan:
        """Gọi trong transaction."""
        try:
            return lock_plan(pk, self.user)
        except ValidationError as error:
            raise Http404 from error

    def find_rule(self, rule_kind: str, pk: int) -> Any:
        """Luật để sửa hoặc xoá.

        Luật trỏ tới tài sản mà người này không thấy thì coi như không có, nếu không form sẽ lộ tên
        tài sản của Site khác.
        """
        if rule_kind not in RULE_FORMS:
            raise Http404
        model: Any = RULE_FORMS[rule_kind][0]
        rules = model.objects.visible_to(self.user).select_related("plan__asset")
        rule = get_object_or_404(rules, pk=pk)
        if not visible_assets(self.user).filter(pk=rule.target.pk).exists():
            raise Http404
        return rule
