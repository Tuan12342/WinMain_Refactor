from __future__ import annotations

from typing import Any

from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views import View

from apps.core.forms import StyledFormMixin
from apps.core.imports.receipts import claim, issue
from apps.core.scope import Scope

from .models import StockReport
from .report import MAX_BYTES, ReportProblem, read_report, read_upload
from .services import Plan, make_plan, save_report

HISTORY = 10
ALREADY_USED = "Lần xem trước này đã được nạp hoặc đã hết hạn. Tải file lên lại nếu vẫn cần nạp."


class ReportForm(StyledFormMixin):
    file = forms.FileField(
        label="File báo cáo (.txt)",
        widget=forms.ClearableFileInput(attrs={"accept": ".txt,text/plain"}),
    )


class StockImportView(PermissionRequiredMixin, View):
    """Tải lên → xem trước → xác nhận. Máy chủ không giữ file giữa hai bước."""

    scope = Scope.GLOBAL
    permission_required = "inventory.add_stockreport"

    def get(self, request: HttpRequest) -> HttpResponse:
        return self.show(ReportForm())

    def post(self, request: HttpRequest) -> HttpResponse:
        confirmed = "content" in request.POST
        form = ReportForm() if confirmed else ReportForm(request.POST, request.FILES)
        if not confirmed and not form.is_valid():
            return self.show(form)
        try:
            text = request.POST["content"] if confirmed else read_upload(form.cleaned_data["file"])
            report = read_report(text)
            if not confirmed:
                return self.show(form, plan=make_plan(report), content=text)
            with transaction.atomic():
                if not claim(request.user, request.POST.get("token", "")):
                    raise ReportProblem(ALREADY_USED)
                saved = save_report(report, by=request.user)  # type: ignore[arg-type]
        except ReportProblem as problem:
            return self.show(form, problem=str(problem))
        messages.success(
            request,
            f"Đã nạp {saved.item_count} dòng tồn, thêm {saved.new_part_count} vật tư mới.",
        )
        return redirect("core:list", "stock")

    def show(
        self, form: ReportForm, *, plan: Plan | None = None, content: str = "", problem: str = ""
    ) -> HttpResponse:
        context: dict[str, Any] = {
            "form": form,
            "plan": plan,
            "content": content,
            "token": issue(self.request.user) if plan else "",
            "problem": problem,
            "max_mb": MAX_BYTES // 1024**2,
            "history": StockReport.objects.select_related("imported_by")[:HISTORY],
        }
        return render(self.request, "inventory/import.html", context)
