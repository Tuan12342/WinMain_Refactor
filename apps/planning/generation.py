"""Sinh phiếu theo luật thời gian.

Thứ tự khoá: cây tài sản → thông số → phiếu → kế hoạch → luật → bộ đếm. Mọi đường sinh phiếu và
mọi đường sửa kế hoạch đều giữ khoá cây, nên chúng không chạy chồng lên nhau.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.assets.services import lock_asset_tree
from apps.core.models import GeneralSetting
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import unfinished

from . import journal
from .builder import build_work_order, effective
from .models import GenerationLog, MaintenancePlan
from .rule_models import Rule, TimeRule
from .schedule import GenerationDecision, due_to_generate, nth_due

SWITCHED_OFF = "Tự sinh phiếu đang tắt trong Cấu hình chung."
PROJECT_DROPPED = "Bỏ dự án vì không thuộc Site của tài sản."


@dataclass
class RunResult:
    created: list[WorkOrder] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    """Vì sao từng luật không sinh phiếu ở lượt này."""


def generation_enabled() -> bool:
    return GeneralSetting.current().generation_enabled


def lock_rule(model: Any, pk: int) -> Any:
    """Luật còn được phép sinh phiếu, đã khoá cùng kế hoạch của nó. None là không còn."""
    plan = model.objects.filter(pk=pk).values_list("plan", flat=True).first()
    if plan is None:
        return None
    MaintenancePlan.objects.select_for_update().filter(pk=plan).first()
    model.objects.select_for_update().filter(pk=pk).first()
    return model.objects.generating().select_related("plan__asset").filter(pk=pk).first()


def open_order(rule: Rule) -> WorkOrder | None:
    """Phiếu chưa đóng của luật này."""
    orders: Any = WorkOrder.objects.filter(**{f"{rule.kind}_rule": rule.pk})
    found: WorkOrder | None = orders.filter(unfinished()).order_by("pk").first()
    return found


def blocked_reason(rule: Rule) -> str:
    """Tài sản đã ngừng dùng thì không sinh phiếu, dù kế hoạch còn được duyệt."""
    status = rule.target.status
    if status is None or not status.blocks_generation:
        return ""
    return f"Tài sản đang ở trạng thái “{status}”."


def project_note(order: WorkOrder, rule: Rule) -> str:
    dropped = order.project_id is None and effective(rule.plan, rule, "project") is not None
    return PROJECT_DROPPED if dropped else ""


def run_time_rules(
    now: datetime,
    *,
    plan: MaintenancePlan | None = None,
    should_stop: Callable[[], bool] = lambda: False,
) -> RunResult:
    """Một lượt: mỗi luật tối đa một phiếu, mỗi luật một transaction."""
    result = RunResult()
    if not generation_enabled():
        result.reasons.append(SWITCHED_OFF)
        return result
    rules = TimeRule.objects.generating()
    if plan is not None:
        rules = rules.filter(plan=plan)
    for rule in list(rules.order_by("pk")):
        if should_stop():
            break
        _run_one(rule, now, result)
    return result


def _run_one(rule: TimeRule, now: datetime, result: RunResult) -> None:
    """Lỗi nào của luật này, kể cả lúc tính kỳ, cũng không được chặn các luật sau."""
    due = rule.next_due or rule.anchor_at
    try:
        decision = due_to_generate(rule.data, now)
        # Chưa tới lượt thì khỏi khoá; tới lượt thì tính lại sau khi khoá.
        if decision.due is None:
            result.reasons.append(waiting_reason(rule, decision))
            return
        due = decision.due
        with transaction.atomic():
            order, reason = generate_period(rule.pk, now)
    except Exception as error:
        reason = journal.write_failure(rule, due, error)
        result.failures.append(f"{rule.name}: {reason}")
        return
    if order is not None:
        result.created.append(order)
    elif reason:
        result.reasons.append(f"{rule.name}: {reason}")


def generate_period(pk: int, now: datetime) -> tuple[WorkOrder | None, str]:
    """Trả phiếu vừa sinh, hoặc lý do không sinh."""
    lock_asset_tree()
    rule: TimeRule | None = lock_rule(TimeRule, pk)
    if rule is None:
        return None, "luật vừa bị tắt, bị xoá hoặc kế hoạch vừa bị huỷ duyệt."
    decision = due_to_generate(rule.data, now)
    if decision.due is None:
        return None, "phiên khác vừa sinh phiếu của kỳ này."
    if rule.is_floating and (waiting := open_order(rule)):
        return None, f"lịch động, đang chờ đóng phiếu {waiting.code}."
    blocked = blocked_reason(rule)
    if blocked and decision.due > now:
        # Kỳ sinh trước cho tương lai thì để nguyên: tới ngày đó máy có thể đã được dùng lại.
        return None, blocked
    notes = []
    if decision.skipped:
        notes.append(f"Bỏ qua {decision.skipped} kỳ đã lỡ.")
    order = None
    # Dữ liệu chuyển từ site cũ có thể đã có phiếu của kỳ này: đi tiếp, không báo lỗi mãi.
    existing = WorkOrder.objects.filter(time_rule=rule, scheduled_for=decision.due).first()
    if blocked:
        # Vẫn sang kỳ sau: mỗi kỳ một dòng nhật ký, và dùng lại tài sản thì không sinh bù.
        notes.append(blocked)
    elif existing is None:
        order = build_work_order(rule.plan, rule, scheduled_for=decision.due)
        notes.append(project_note(order, rule))
    else:
        notes.append(f"Kỳ này đã có phiếu {existing.code}.")
    TimeRule.objects.filter(pk=pk).update(
        next_due=decision.next_due, last_scheduled_for=decision.due
    )
    outcome = journal.Result.CREATED if order else journal.Result.SKIPPED
    journal.write(rule, decision.due, outcome, " ".join(filter(None, notes)), order or existing)
    stale = GenerationLog.objects.filter(kind=rule.kind, rule_id=pk)
    journal.settle(stale, "Đã sinh phiếu cho kỳ sau.")
    return order, "" if order else notes[-1]


def waiting_reason(rule: TimeRule, decision: GenerationDecision) -> str:
    if decision.next_due is None:
        return f"{rule.name}: luật đã hết hạn."
    opens = nth_due(decision.next_due, rule.frequency, rule.data.unit, -rule.periods_ahead)
    return f"{rule.name}: kỳ {shown(decision.next_due)}, tới {shown(opens)} mới sinh."


def shown(moment: datetime) -> str:
    return f"{timezone.localtime(moment):%d-%m-%Y %H:%M}"
