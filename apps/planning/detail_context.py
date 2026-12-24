"""Dữ liệu cho trang kế hoạch."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.urls import reverse
from django.utils import timezone

from apps.assets.scoping import visible_assets
from apps.core.formats import format_number
from apps.core.stale import original_values
from apps.workorders.models import WorkOrder
from apps.workorders.redaction import OTHER_SITE

from .approval import APPROVE
from .generation import SWITCHED_OFF, blocked_reason, generation_enabled, shown
from .lines import make_panel, may_edit
from .models import EventRule, MaintenancePlan, MeterRule, TimeRule
from .schedule import due_to_generate

MAX_ORDERS = 50
# Tên tab trên URL → nhãn và các ô nhập nằm trong tab. Ô không kể ở đây nằm ở phần đầu trang.
TABS: dict[str, tuple[str, tuple[str, ...]]] = {
    "general": (
        "Tổng quát",
        (
            "assignee",
            "approver",
            "project",
            "work_order_type",
            "priority",
            "error_type",
            "completion_days",
            "overview",
            "description",
        ),
    ),
    "rules": ("Lịch sinh phiếu", ()),
    "tasks": ("Công việc", ("tasks", "task_groups")),
    "parts": ("Vật tư", ()),
    "email": ("Email", ("email_recipients",)),
    "notes": ("Ghi chú", ("admin_note",)),
    "history": ("Lịch sử", ()),
}


@dataclass(frozen=True)
class Action:
    key: str
    label: str
    confirm: str = ""


@dataclass(frozen=True)
class RuleRow:
    rule: Any
    place: str
    """Tài sản của phiếu sinh ra."""
    condition: str
    following: str
    """Kỳ hoặc mốc kế tiếp."""
    can_open: bool
    blocked: str
    """Vì sao luật đang bật mà không sinh phiếu."""


def rule_tables(plan: MaintenancePlan, user: Any) -> list[dict[str, Any]]:
    tables: tuple[tuple[str, str, str, Any], ...] = (
        ("time", "Theo thời gian", "Kỳ kế tiếp", TimeRule.objects.select_related("asset__status")),
        (
            "meter",
            "Theo thông số",
            "Mốc kế tiếp",
            MeterRule.objects.select_related("meter__asset__status", "meter__uom"),
        ),
        (
            "event",
            "Theo sự kiện",
            "",
            EventRule.objects.select_related("asset__status", "event_type"),
        ),
    )
    found = [
        (kind, title, following, list(rules.filter(plan=plan).order_by("pk")))
        for kind, title, following, rules in tables
    ]
    places = set()
    for *_, rules in found:
        for rule in rules:
            rule.plan = plan
            places.add(rule.target.pk)
    seen = set(visible_assets(user).filter(pk__in=places).values_list("pk", flat=True))
    return [
        {
            "kind": kind,
            "title": title,
            "following": following,
            "rows": [rule_row(rule, rule.target.pk in seen) for rule in rules],
            "add_url": reverse("planning:rule_create", args=[plan.pk, kind]),
        }
        for kind, title, following, rules in found
    ]


def rule_row(rule: Any, visible: bool) -> RuleRow:
    following = ""
    if rule.kind == "time":
        following = following_period(rule)
    elif rule.kind == "meter" and rule.next_value is not None:
        following = format_number(rule.next_value)
    place = str(rule.target) if visible else OTHER_SITE
    condition = rule.condition if visible else rule.public_condition
    return RuleRow(rule, place, condition, following, visible, blocked_reason(rule))


def following_period(rule: TimeRule) -> str:
    if rule.last_scheduled_for is None:
        if due_to_generate(rule.data, timezone.now()).due is not None:
            return "Lượt chạy tới" if rule.plan.approved else "Khi duyệt"
    elif rule.next_due is not None:
        return shown(rule.next_due)
    return "Đã hết hạn"


def plan_actions(plan: MaintenancePlan, user: Any) -> dict[str, list[Action]]:
    main, side, more = [], [], []
    if user.has_perm(APPROVE):
        if plan.approved:
            text = "Kế hoạch ngừng sinh phiếu cho tới khi được duyệt lại. Phiếu đã sinh giữ nguyên."
            more.append(Action("unapprove", "Huỷ duyệt", text))
        else:
            main.append(Action("approve", "Xem trước và duyệt"))
    if plan.approved and may_generate(user):
        side.append(Action("generate", "Sinh lịch ngay bây giờ"))
    if user.has_perm("planning.delete_maintenanceplan"):
        more.append(Action("delete", "Xoá kế hoạch…"))
    return {"main": main, "side": side, "more": more}


def may_generate(user: Any) -> bool:
    return bool(user.has_perm(APPROVE)) or may_edit(user)


def history_context(plan: MaintenancePlan, user: Any) -> dict[str, Any]:
    if not user.has_perm("workorders.view_workorder"):
        return {}
    orders = WorkOrder.objects.visible_to(user).filter(plan=plan)
    logs_url = f"{reverse('core:list', args=['generation-logs'])}?plan={plan.pk}"
    return {
        "shows_orders": True,
        "orders": list(orders.select_related("status").order_by("-pk")[:MAX_ORDERS]),
        "order_count": orders.count(),
        "orders_url": f"{reverse('core:list', args=['work-orders'])}?plan={plan.pk}",
        "logs_url": logs_url if user.has_perm("planning.view_generationlog") else "",
    }


def detail_context(
    plan: MaintenancePlan, form: Any, user: Any, tab: str, problems: list[str]
) -> dict[str, Any]:
    wrong = set(form.errors) if form is not None and form.is_bound else set()
    tabs = [
        {"key": key, "label": label, "has_error": bool(wrong & set(fields))}
        for key, (label, fields) in TABS.items()
    ]
    # Có ô sai thì mở tab chứa ô sai đầu tiên, trừ khi tab đang mở cũng có ô sai.
    in_error = [str(item["key"]) for item in tabs if item["has_error"]]
    if in_error and tab not in in_error:
        tab = in_error[0]
    return {
        "object": plan,
        "record": plan,
        "plan": plan,
        "form": form,
        "problems": [*problems, *(form.non_field_errors() if wrong else [])],
        "version": form.version if form is not None else "",
        "original": original_values(form),
        "tabs": tabs,
        "active_tab": tab if tab in TABS else "general",
        "back_url": reverse("core:list", args=["maintenance-plans"]),
        "actions": plan_actions(plan, user),
        "related_assets": plan.related_assets.all().visible_to(user),  # type: ignore[attr-defined]
        "rule_tables": rule_tables(plan, user),
        "can_edit": may_edit(user),
        "panel": make_panel(plan, user),
        "switched_off": "" if generation_enabled() else SWITCHED_OFF,
        "max_orders": MAX_ORDERS,
    } | history_context(plan, user)
