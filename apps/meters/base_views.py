"""Phần chung của các trang thông số: quyền, tìm bản ghi trong Site, form và trang xác nhận xoá."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from apps.core.scope import Scope
from apps.core.stale import merge_stale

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
        """Form sửa, trong đó ô người dùng không đụng tới lấy theo bản đang lưu.

        Gọi khi đang giữ khoá. Hai người cùng sửa một ô thì báo lỗi, chưa lưu.
        """
        data, clashes = merge_stale(self.request.POST, make_form())
        form = make_form(data)
        if form.is_valid() and clashes:
            form.add_error(
                None, f"Người khác cũng vừa sửa: {'; '.join(clashes)}. Kiểm lại các ô này rồi lưu."
            )
        return form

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


def saved(form: Any) -> Any:
    """Bản ghi vừa lưu; None khi form sai hoặc dịch vụ từ chối, lỗi đã nằm trong form."""
    if not form.is_valid():
        return None
    try:
        return form.save()
    except ValidationError as error:
        form.add_error(None, error)
        return None


class ConfirmDeleteView(MeterPageView):
    noun = ""

    def find(self, pk: int) -> Any:
        raise NotImplementedError

    def remove(self, item: Any) -> None:
        raise NotImplementedError

    def back_url(self, item: Any) -> str:
        raise NotImplementedError

    def done_url(self, item: Any) -> str:
        return self.back_url(item)

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        return self.show(self.find(pk))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        item = self.find(pk)
        name, url = str(item), self.done_url(item)
        try:
            self.remove(item)
        except ValidationError as error:
            return self.show(item, " ".join(error.messages))
        messages.success(request, f"Đã xoá {self.noun} “{name}”.")
        return redirect(url)

    def show(self, item: Any, error: str = "") -> HttpResponse:
        context = {
            "title": f"Xoá {self.noun}",
            "noun": self.noun,
            "object": item,
            "back_url": self.back_url(item),
            "error": error,
        }
        return render(self.request, "core/crud/delete.html", context, status=409 if error else 200)
