"""Duyệt kế hoạch và xem trước những gì sẽ sinh ra."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.core.chatter.services import log_event

from .generation import RunResult, blocked_reason, open_order, run_time_rules
from .models import EventRule, MaintenancePlan, MeterRule, TimeRule
from .schedule import due_to_generate
from .services import lock_plan, revoke_approval

if TYPE_CHECKING:
    from apps.accounts.models import User

APPROVE = "accounts.plan_approve"
NO_RULES = "Kế hoạch chưa có luật nào đang bật. Thêm luật rồi duyệt."
CHANGED = "Kế hoạch vừa được sửa ở phiên khác. Xem lại các luật dưới đây rồi duyệt."


@dataclass(frozen=True)
class Forecast:
    """Một luật thời gian sẽ làm gì ở lượt chạy tại một thời điểm."""

    rule: TimeRule
    due: datetime | None
    """Kỳ sẽ sinh phiếu ngay."""
    next_due: datetime | None
    skipped: int
    waiting: str
    """Mã phiếu mà luật động đang chờ đóng."""
    blocked: str = ""
    """Vì sao tài sản không được sinh phiếu."""


def forecast(rule: TimeRule, now: datetime) -> Forecast:
    decision = due_to_generate(rule.data, now)
    waiting = open_order(rule) if rule.is_floating and decision.due else None
    if waiting:
        return Forecast(rule, None, None, 0, waiting.code)
    if blocked := blocked_reason(rule):
        early = decision.due is not None and decision.due > now
        following = decision.due if early else decision.next_due
        return Forecast(rule, None, following, 0, "", blocked)
    return Forecast(rule, decision.due, decision.next_due, decision.skipped, "")


def active_rules(plan: MaintenancePlan, model: Any) -> list[Any]:
    return list(model.objects.filter(plan=plan, active=True).order_by("pk"))


def preview_approval(plan: MaintenancePlan, now: datetime) -> list[Forecast]:
    rules = TimeRule.objects.filter(plan=plan, active=True).with_target().order_by("pk")
    return [forecast(rule, now) for rule in rules]


def approve_plan(
    plan: MaintenancePlan, *, by: User, now: datetime, version: str | None = None
) -> RunResult:
    """Duyệt rồi sinh ngay các phiếu tới lượt. `version`: bản kế hoạch mà người duyệt đã xem."""
    check_approver(by)
    with transaction.atomic():
        current = lock_plan(plan.pk, by)
        if current.approved:
            raise ValidationError("Kế hoạch đã được duyệt.")
        if version is not None and version != current.updated_at.isoformat():
            raise ValidationError(CHANGED)
        if not any(active_rules(current, model) for model in (TimeRule, MeterRule, EventRule)):
            raise ValidationError(NO_RULES)
        current.approved, current.approved_by, current.approved_at = True, by, now
        current.updated_by = by
        current.save(
            update_fields=["approved", "approved_by", "approved_at", "updated_by", "updated_at"]
        )
        log_event(current, "approved", "Phê duyệt", "Chưa duyệt", "Đã duyệt", by)
        return run_time_rules(now, plan=current)


def unapprove_plan(plan: MaintenancePlan, *, by: User) -> None:
    check_approver(by)
    with transaction.atomic():
        if not revoke_approval(lock_plan(plan.pk, by), by=by):
            raise ValidationError("Kế hoạch chưa được duyệt.")


def check_approver(by: User) -> None:
    if not by.has_perm(APPROVE):
        raise PermissionDenied("Bạn không có quyền duyệt hoặc huỷ duyệt kế hoạch.")
