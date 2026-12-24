"""Sửa tại chỗ bảng vật tư của kế hoạch và của luật."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponseBase

from apps.core.chatter.services import log_event
from apps.core.lines.section import LinePanel, LineSection
from apps.core.lines.views import LineActions, LineListActions, LineOwnerView

from .base_views import PlanPageView
from .lines import PLAN_SECTIONS, RULE_SECTIONS, make_panel, may_edit
from .models import MaintenancePlan
from .services import touch


class PlanOwnerView(LineOwnerView, PlanPageView):
    sections = PLAN_SECTIONS

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm(self.permission):
            raise PermissionDenied
        self.user = request.user
        self.keys = {name: kwargs.pop(name) for name in ("rule_kind", "pk") if name in kwargs}
        self.owner = self.find_owner()
        if request.method == "POST" and not may_edit(self.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def find_owner(self) -> Any:
        return self.find_plan(self.keys["pk"])

    def owner_plan(self) -> MaintenancePlan:
        plan: MaintenancePlan = self.owner
        return plan

    def log_label(self) -> str:
        return "Vật tư"

    def lock(self, key: str) -> None:
        self.lock_plan(self.owner_plan().pk)
        self.owner = self.find_owner()

    def make_panel(self, key: str, **options: Any) -> LinePanel:
        return make_panel(self.owner, self.user, **options)

    def log(self, section: LineSection, old: str, new: str) -> None:
        plan = self.owner_plan()
        log_event(plan, section.key, self.log_label(), old, new, self.user)
        touch(plan, self.user)


class RuleOwnerView(PlanOwnerView):
    sections = RULE_SECTIONS

    def find_owner(self) -> Any:
        return self.find_rule(self.keys["rule_kind"], self.keys["pk"])

    def owner_plan(self) -> MaintenancePlan:
        plan: MaintenancePlan = self.owner.plan
        return plan

    def log_label(self) -> str:
        return f"Vật tư của luật {self.owner.name}"[:128]


class PlanLineListView(LineListActions, PlanOwnerView):
    pass


class PlanLineView(LineActions, PlanOwnerView):
    pass


class RuleLineListView(LineListActions, RuleOwnerView):
    pass


class RuleLineView(LineActions, RuleOwnerView):
    pass
