"""Bảng vật tư của kế hoạch và của từng luật."""

from __future__ import annotations

from typing import Any

from django.urls import reverse

from apps.core.forms import ActiveChoicesForm
from apps.core.lines.section import LinePanel, LineSection
from apps.core.lists.definition import Column
from apps.core.lists.lookups import LookupSelect

from .models import MaintenancePlan, PlanPart, RulePart

FIELDS = ("part", "quantity", "price", "uom")
COLUMNS = (
    Column("part", "Vật tư"),
    Column("quantity", "SL", kind="money"),
    Column("price", "Giá", kind="money"),
    Column("uom", "ĐVT"),
)


class PlanPartForm(ActiveChoicesForm):
    class Meta:
        model = PlanPart
        fields = FIELDS
        widgets = {"part": LookupSelect("parts")}


class RulePartForm(ActiveChoicesForm):
    class Meta:
        model = RulePart
        fields = FIELDS
        widgets = {"part": LookupSelect("parts")}


def _section(form: Any) -> LineSection:
    return LineSection(
        "parts",
        "Vật tư",
        "vật tư",
        form,
        COLUMNS,
        lambda lines: lines.select_related("part", "uom"),
        "part",
        ("uom", "price"),
    )


PLAN_SECTIONS = {"parts": _section(PlanPartForm)}
RULE_SECTIONS = {"parts": _section(RulePartForm)}


def may_edit(user: Any) -> bool:
    return bool(user.has_perm("planning.change_maintenanceplan"))


def make_panel(owner: Any, user: Any, **options: Any) -> LinePanel:
    """`owner`: kế hoạch hoặc một luật."""
    can_edit = may_edit(user)
    if isinstance(owner, MaintenancePlan):
        sections, url = PLAN_SECTIONS, reverse("planning:lines", args=[owner.pk, "parts"])
    else:
        sections = RULE_SECTIONS
        url = reverse("planning:rule_lines", args=[owner.kind, owner.pk, "parts"])
    return LinePanel(sections["parts"], owner, url, can_edit, can_delete=can_edit, **options)
