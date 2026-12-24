"""Trang thêm, sửa, xoá một luật của kế hoạch."""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.core.crud.deletion import ConfirmDeleteMixin
from apps.core.forms import saved
from apps.core.stale import merged_form, original_values

from .base_views import PlanPageView
from .form_base import CONTENT
from .lines import make_panel
from .models import MaintenancePlan
from .rule_forms import COMMON, RULE_FORMS
from .services import delete_rule, rule_saved, rule_text
from .views import NEEDS_APPROVAL

TITLES = {"time": "luật thời gian", "meter": "luật thông số", "event": "luật sự kiện"}


def plan_rules_url(plan_pk: int) -> str:
    return f"{reverse('planning:detail', args=[plan_pk])}?tab=rules"


class RulePageView(PlanPageView):
    permission = "planning.change_maintenanceplan"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if kwargs["rule_kind"] not in RULE_FORMS:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def finish(self, rule: Any, *, old: str, changed: list[str]) -> HttpResponse:
        """Trong transaction đang giữ khoá kế hoạch, ngay sau khi luật được ghi."""
        revoked = rule_saved(rule, old=old, changed=changed, by=self.user)
        verb = "lưu" if old else "thêm"
        messages.success(self.request, f"Đã {verb} {TITLES[rule.kind]} “{rule.name}”.")
        if revoked:
            messages.error(self.request, NEEDS_APPROVAL)
        return redirect(plan_rules_url(rule.plan_id))

    def show(
        self, kind: str, plan: MaintenancePlan, form: Any, rule: Any = None, original: str = ""
    ) -> HttpResponse:
        context = {
            "kind": kind,
            "title": f"{'Sửa' if rule else 'Thêm'} {TITLES[kind]}",
            "plan": plan,
            "form": form,
            "rule": rule,
            "original": original,
            "common_fields": [form[name] for name in COMMON],
            "when_fields": [form[name] for name in form.when_fields],
            "content_fields": [form[name] for name in CONTENT],
            "panel": make_panel(rule, self.user) if rule else None,
            "back_url": plan_rules_url(plan.pk),
        }
        return render(self.request, "planning/rule_form.html", context)


class RuleCreateView(RulePageView):
    def get(self, request: HttpRequest, pk: int, rule_kind: str) -> HttpResponse:
        plan = self.find_plan(pk)
        initial = {"time": {"anchor_at": timezone.now()}, "event": {"asset": plan.asset}}
        form = self.make_form(rule_kind, plan, initial=initial.get(rule_kind))
        return self.show(rule_kind, plan, form)

    def post(self, request: HttpRequest, pk: int, rule_kind: str) -> HttpResponse:
        with transaction.atomic():
            plan = self.lock_plan(pk)
            form = self.make_form(rule_kind, plan, request.POST)
            if rule := saved(form):
                return self.finish(rule, old="", changed=[])
        return self.show(rule_kind, plan, form)

    def make_form(self, kind: str, plan: MaintenancePlan, data: Any = None, **options: Any) -> Any:
        return RULE_FORMS[kind][1](data, user=self.user, plan=plan, **options)


class RuleUpdateView(RulePageView):
    def get(self, request: HttpRequest, rule_kind: str, pk: int) -> HttpResponse:
        rule = self.find_rule(rule_kind, pk)
        form = self.make_form(rule_kind, pk)
        return self.show(rule_kind, rule.plan, form, rule, original_values(form))

    def post(self, request: HttpRequest, rule_kind: str, pk: int) -> HttpResponse:
        rule = self.find_rule(rule_kind, pk)
        with transaction.atomic():
            self.lock_plan(rule.plan_id)
            # Đóng phiếu chỉ khoá phiếu và luật: khoá luật rồi mới đọc, khỏi ghi đè lịch vừa tính.
            type(rule).objects.select_for_update().filter(pk=pk).first()
            old = rule_text(self.find_rule(rule_kind, pk))
            form = merged_form(lambda data=None: self.make_form(rule_kind, pk, data), request.POST)
            if form.is_valid() and not form.has_changed():
                return redirect(plan_rules_url(rule.plan_id))
            if current := saved(form):
                return self.finish(current, old=old, changed=form.changed_data)
        original = original_values(self.make_form(rule_kind, pk))
        return self.show(rule_kind, rule.plan, form, rule, original)

    def make_form(self, kind: str, pk: int, data: Any = None) -> Any:
        rule = self.find_rule(kind, pk)
        return RULE_FORMS[kind][1](data, user=self.user, instance=rule, plan=rule.plan)


class RuleDeleteView(ConfirmDeleteMixin, PlanPageView):
    permission = "planning.change_maintenanceplan"

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        self.rule_kind = kwargs.pop("rule_kind")
        self.noun = TITLES.get(self.rule_kind, "")
        return super().dispatch(request, *args, **kwargs)

    def find(self, pk: int) -> Any:
        return self.find_rule(self.rule_kind, pk)

    def remove(self, item: Any) -> None:
        delete_rule(item, by=self.user)

    def back_url(self, item: Any) -> str:
        return plan_rules_url(item.plan_id)
