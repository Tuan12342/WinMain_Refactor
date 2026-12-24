"""Phần chung của các trang thông số: quyền, tìm bản ghi trong Site, form và trang xác nhận xoá."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, render
from django.views import View

from apps.core.crud.deletion import ConfirmDeleteMixin
from apps.core.scope import Scope
from apps.core.stale import merged_form

from .models import Meter, MeterReading


class MeterPageView(View):
    scope = Scope.SITE
    permission = "meters.view_meter"
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perms({"meters.view_meter", self.permission}):
            raise PermissionDenied
        self.user = request.user
        return super().dispatch(request, *args, **kwargs)

    def find_meter(self, pk: int) -> Meter:
        meters = Meter.objects.visible_to(self.user).select_related("asset", "uom")
        return get_object_or_404(meters, pk=pk)

    def find_reading(self, pk: int) -> MeterReading:
        readings = MeterReading.objects.visible_to(self.user).select_related("meter__asset")
        return get_object_or_404(readings, pk=pk)

    def merged(self, make_form: Callable[..., Any]) -> Any:
        return merged_form(make_form, self.request.POST)

    def show_form(
        self, form: Any, title: str, back_url: str, delete_url: str = "", original: str = ""
    ) -> HttpResponse:
        context = {
            "form": form,
            "title": title,
            "back_url": back_url,
            "delete_url": delete_url,
            "original": original,
        }
        return render(self.request, "meters/form.html", context)


class ConfirmDeleteView(ConfirmDeleteMixin, MeterPageView):
    pass
