from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.core.export_log import log_export
from apps.core.lists.export import CONTENT_TYPE
from apps.core.scope import Scope

from .definitions import REPORTS, Report
from .table_export import write_report

PREVIEW_ROWS = 50


class ReportView(View):
    """Form lọc và phần xem trước. URL trống thì chỉ hiện form."""

    scope = Scope.SITE
    report: Report
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        report = REPORTS.get(kwargs.pop("report"))
        if report is None:
            raise Http404
        if not report.allows(request.user):
            raise PermissionDenied
        self.report, self.user = report, request.user
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest) -> HttpResponseBase:
        form = self.report.form_class(request.GET or None, user=self.user)
        context: dict[str, Any] = {
            "report": self.report,
            "form": form,
            "export_url": reverse("reports:export", args=[self.report.key]),
        }
        if form.is_valid():
            context |= self.preview(form.cleaned_data)
        return render(request, "reports/report.html", context)

    def preview(self, data: dict[str, Any]) -> dict[str, Any]:
        report = self.report
        items = report.rows(self.user, data)
        shown = [
            {
                "url": reverse(report.detail_url, args=[item.pk]),
                "cells": [(column, column.value(item), None) for column in report.columns],
            }
            for item in items[:PREVIEW_ROWS]
        ]
        sums = report.sums(items)
        return {
            "is_ready": True,
            "rows": shown,
            "total": items.count(),
            "sums": [(column, sums.get(column.path)) for column in report.columns] if sums else [],
            "left_out": report.left_out(self.user, data),
        }


class ReportExportView(ReportView):
    def get(self, request: HttpRequest) -> HttpResponseBase:
        report = self.report
        form = report.form_class(request.GET, user=self.user)
        if not form.is_valid():
            # Trang xem trước hiện lỗi ngay ở từng ô.
            url = reverse("reports:report", args=[report.key])
            return redirect(f"{url}?{request.GET.urlencode()}")
        data, conditions = form.cleaned_data, form.summary()
        items = report.rows(self.user, data)
        log_export(self.user, report.title, describe(conditions), items.count())
        content = write_report(report, items, conditions, report.left_out(self.user, data))
        return workbook_response(content, report.key)


def describe(conditions: list[tuple[str, str]]) -> str:
    return "; ".join(f"{label}: {text}" for label, text in conditions)


def workbook_response(content: Any, name: str) -> HttpResponse | FileResponse:
    filename = f"{name}-{timezone.localtime():%Y%m%d-%H%M}.xlsx"
    return FileResponse(content, as_attachment=True, filename=filename, content_type=CONTENT_TYPE)
