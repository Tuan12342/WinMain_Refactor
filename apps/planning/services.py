"""Ghi kế hoạch và luật. Mọi đường ghi đều giữ khoá cây tài sản, như các đường sinh phiếu."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from functools import partial
from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.assets.services import lock_asset_tree
from apps.core.chatter.services import delete_chatter, log_event
from apps.core.files import delete_files

from . import journal
from .milestones import MILESTONE, reschedule, reset_milestone
from .models import GenerationLog, MaintenancePlan, MeterRule, TimeRule
from .rule_models import Rule
from .triggers import RULE_GONE

if TYPE_CHECKING:
    from apps.accounts.models import User

GONE = "Kế hoạch không còn, hoặc nằm ngoài Site của bạn."


def lock_plan(pk: int, user: User) -> MaintenancePlan:
    """Khoá rồi đọc lại trong phạm vi của `user`. Không thấy thì ném ValidationError."""
    lock_asset_tree()
    MaintenancePlan.objects.select_for_update().filter(pk=pk).first()
    plan = MaintenancePlan.objects.visible_to(user).select_related("asset").filter(pk=pk).first()
    if plan is None:
        raise ValidationError(GONE)
    return plan


def touch(plan: MaintenancePlan, by: User) -> None:
    """`updated_at` phải đổi khi luật đổi, để người đang xem trước lúc duyệt biết là đã cũ."""
    plan.updated_by = by
    plan.save(update_fields=["updated_by", "updated_at"])


def revoke_approval(plan: MaintenancePlan, *, by: User) -> bool:
    """Đưa kế hoạch về chưa duyệt. Phiếu đã sinh giữ nguyên. Trả False nếu vốn chưa duyệt."""
    if not plan.approved:
        return False
    plan.approved, plan.approved_by, plan.approved_at = False, None, None
    plan.updated_by = by
    plan.save(update_fields=["approved", "approved_by", "approved_at", "updated_by", "updated_at"])
    log_event(plan, "approved", "Phê duyệt", "Đã duyệt", "Chưa duyệt", by)
    return True


def rule_text(rule: Rule) -> str:
    state = "" if rule.active else " (đang tắt)"
    return f"{rule.name}: {rule.public_condition}{state}"


def rule_saved(
    rule: Rule, *, old: str, changed: Iterable[str], by: User, now: datetime | None = None
) -> bool:
    """Gọi ngay sau khi ghi luật, trong transaction đang giữ khoá kế hoạch.

    `old`: `rule_text` trước khi sửa, trống khi vừa thêm. Trả True nếu kế hoạch phải duyệt lại.
    """
    adding, names = not old, set(changed)
    if isinstance(rule, MeterRule):
        reset_milestone(rule, MILESTONE if adding else names)
    elif isinstance(rule, TimeRule):
        reschedule(rule, names, now or timezone.now())
    new = rule_text(rule)
    if new == old:
        labels = [str(rule._meta.get_field(name).verbose_name) for name in sorted(names)]  # type: ignore[union-attr]
        new += f" (sửa: {', '.join(labels)})"
    log_event(rule.plan, "rules", str(rule._meta.verbose_name).capitalize(), old, new, by)
    touch(rule.plan, by)
    # Luật đang tắt không sinh phiếu; lúc bật lại thì ô `active` đổi và kế hoạch phải duyệt lại.
    reschedules = adding or bool(names & set(rule.schedule_fields))
    return rule.active and reschedules and revoke_approval(rule.plan, by=by)


@transaction.atomic
def delete_rule(rule: Any, *, by: User) -> None:
    """Phiếu đã sinh vẫn còn, chỉ mất liên kết tới luật."""
    plan = lock_plan(rule.plan_id, by)
    current = plan_rules(plan, type(rule)).filter(pk=rule.pk).first()
    if current is None:
        raise ValidationError("Luật này vừa bị xoá ở phiên khác.")
    label = str(current._meta.verbose_name).capitalize()
    log_event(plan, "rules", label, rule_text(current), "Đã xoá", by)
    journal.settle(GenerationLog.objects.filter(kind=rule.kind, rule_id=rule.pk), RULE_GONE)
    current.delete()
    touch(plan, by)


def plan_rules(plan: MaintenancePlan, model: Any) -> Any:
    return model.objects.filter(plan=plan)


@transaction.atomic
def delete_plan(plan: MaintenancePlan, *, by: User) -> None:
    """Chỉ xoá được kế hoạch chưa sinh phiếu nào."""
    current = lock_plan(plan.pk, by)
    if current.work_orders.exists():
        raise ValidationError("Kế hoạch đã sinh phiếu nên không xoá được. Hãy huỷ duyệt.")
    files = delete_chatter(current)
    current.delete()
    transaction.on_commit(partial(delete_files, files), robust=True)
