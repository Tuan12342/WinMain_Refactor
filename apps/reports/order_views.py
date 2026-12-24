"""In một phiếu: M1 (PDF) và M2 (Excel)."""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.core.export_log import log_export
from apps.core.scope import Scope
from apps.workorders.models import WorkOrder
from apps.workorders.printing import may_print

from .definitions import VIEW_ORDERS
from .pdf import render_pdf
from .periodic import SIGNERS, TITLE, PeriodicForm, write_periodic
from .views import workbook_response


class OrderPrintView(View):
    scope = Scope.SITE
    user: Any
    order: WorkOrder

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm(VIEW_ORDERS):
            raise PermissionDenied
        self.user = request.user
        orders = WorkOrder.objects.visible_to(self.user).select_related(
            "asset", "status", "assignee"
        )
        self.order = get_object_or_404(orders, pk=kwargs.pop("pk"))
        if not may_print(self.order):
            # Nút đã ẩn; tới đây là do trạng thái vừa đổi hoặc mở lại link cũ.
            messages.error(request, f"Không in được phiếu ở trạng thái “{self.order.status}”.")
            return redirect("workorders:detail", self.order.pk)
        return super().dispatch(request, *args, **kwargs)


class MaintenanceSheetView(OrderPrintView):
    """M1."""

    def get(self, request: HttpRequest) -> HttpResponse:
        order = self.order
        context = {
            "order": order,
            "tasks": order.tasks.select_related("task", "assignee"),
            "parts": order.parts.select_related("part", "uom"),
            "signers": SIGNERS,
            "printed_at": timezone.localtime(),
        }
        content = render_pdf("reports/maintenance_sheet.html", context)
        log_export(self.user, "Phiếu thực hiện bảo trì (M1)", order.code, 1)
        response = HttpResponse(content, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{order.code}.pdf"'
        return response


class PeriodicSheetView(OrderPrintView):
    """M2: chọn phiếu đột xuất in kèm."""

    def get(self, request: HttpRequest) -> HttpResponseBase:
        return self.show(PeriodicForm(order=self.order, user=self.user))

    def show(self, form: PeriodicForm) -> HttpResponse:
        context = {
            "order": self.order,
            "form": form,
            "back_url": reverse("workorders:detail", args=[self.order.pk]),
        }
        return render(self.request, "reports/periodic.html", context)


class PeriodicExportView(PeriodicSheetView):
    def get(self, request: HttpRequest) -> HttpResponseBase:
        form = PeriodicForm(request.GET, order=self.order, user=self.user)
        if not form.is_valid():
            return self.show(form)
        extra = list(form.cleaned_data["orders"])
        codes = ", ".join(item.code for item in (self.order, *extra))
        content = write_periodic(self.order, extra)
        log_export(self.user, f"{TITLE} (M2)", codes, 1 + len(extra))
        return workbook_response(content, f"m2-{self.order.code}")
