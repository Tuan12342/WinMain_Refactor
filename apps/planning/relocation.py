"""Tài sản đổi vị trí thì dự án của Site cũ không được theo sang kế hoạch ở Site mới."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.utils import timezone

from apps.core.chatter.services import log_event
from apps.workorders.redaction import OTHER_SITE
from apps.workorders.services import keeps_project

from .models import EventRule, MaintenancePlan, MeterRule, TimeRule

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.assets.models import Asset


def release_plan_projects(branch: Asset, destination: Asset, *, by: User) -> None:
    """Gọi trong transaction đang giữ khoá cây; mọi đường sửa kế hoạch cũng giữ khoá này."""
    changes = {"project": None, "updated_by": by, "updated_at": timezone.now()}
    logged: dict[int, MaintenancePlan] = {}
    plans = MaintenancePlan.objects.filter(asset__path__startswith=branch.path)
    for plan in plans.filter(project__isnull=False).select_related("project__site__root"):
        if plan.project is not None and not keeps_project(plan.project, branch, destination):
            MaintenancePlan.objects.filter(pk=plan.pk).update(**changes)
            logged[plan.pk] = plan
    models: tuple[Any, ...] = (TimeRule, MeterRule, EventRule)
    for model in models:
        rules = model.objects.filter(plan__in=plans, project__isnull=False)
        for rule in rules.select_related("plan", "project__site__root"):
            if not keeps_project(rule.project, branch, destination):
                model.objects.filter(pk=rule.pk).update(**changes)
                logged[rule.plan_id] = rule.plan
    for plan in logged.values():
        log_event(plan, "project", "Dự án", OTHER_SITE, "", by)
