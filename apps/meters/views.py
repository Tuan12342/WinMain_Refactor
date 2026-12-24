from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.assets.scoping import visible_assets
from apps.core.formats import format_number
from apps.core.forms import saved
from apps.core.stale import original_values
from apps.planning.notices import tell_generated

from .base_views import ConfirmDeleteView, MeterPageView
from .forms import MeterForm, ReadingForm
from .models import Meter
from .panels import ADD_READING, detail_context
from .services import delete_meter, lock_meters


class MeterCreateView(MeterPageView):
    permission = "meters.add_meter"

    def get(self, request: HttpRequest) -> HttpResponse:
        """`?asset=`: mở từ trang tài sản."""
        given = request.GET.get("asset", "")
        asset = None
        if given.isascii() and given.isdigit() and len(given) < 19:
            asset = visible_assets(self.user).filter(pk=given).first()
        return self.show(MeterForm(user=self.user, initial={"asset": asset}))

    def post(self, request: HttpRequest) -> HttpResponse:
        form = MeterForm(request.POST, user=self.user)
        meter = saved(form)
        if meter is None:
            return self.show(form)
        messages.success(request, f"Đã thêm thông số “{meter.name}”.")
        return redirect("meters:detail", meter.pk)

    def show(self, form: MeterForm) -> HttpResponse:
        return self.show_form(form, "Thêm thông số", reverse("core:list", args=["meters"]))


class MeterDetailView(MeterPageView):
    """GET: trang thông số. POST: cập nhật nhanh một giá trị."""

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        page = request.GET.get("page", "1")
        meter = self.find_meter(pk)
        return render(request, "meters/detail.html", detail_context(meter, self.user, page=page))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        meter = self.find_meter(pk)
        if not self.user.has_perm(ADD_READING):
            raise PermissionDenied
        form = ReadingForm(request.POST, user=self.user, meter=meter)
        reading = saved(form)
        if reading is None:
            return render(request, "meters/detail.html", detail_context(meter, self.user, form))
        messages.success(request, f"Đã ghi {format_number(reading.value)} {meter.uom}.")
        tell_generated(request, [reading])
        return redirect("meters:detail", pk)


class MeterUpdateView(MeterPageView):
    permission = "meters.change_meter"

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        return self.show(pk, self.make_form(pk))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        self.find_meter(pk)
        with transaction.atomic():
            lock_meters([pk])
            form = self.merged(lambda data=None: self.make_form(pk, data))
            meter = saved(form)
        if meter is None:
            return self.show(pk, form)
        messages.success(request, f"Đã lưu thông số “{meter.name}”.")
        return redirect("meters:detail", pk)

    def make_form(self, pk: int, data: Any = None) -> MeterForm:
        return MeterForm(data, user=self.user, instance=self.find_meter(pk))

    def show(self, pk: int, form: MeterForm) -> HttpResponse:
        can_delete = self.user.has_perm("meters.delete_meter")
        return self.show_form(
            form,
            "Sửa thông số",
            reverse("meters:detail", args=[pk]),
            reverse("meters:delete", args=[pk]) if can_delete else "",
            original_values(self.make_form(pk)),
        )


class MeterDeleteView(ConfirmDeleteView):
    permission = "meters.delete_meter"
    noun = "thông số"

    def find(self, pk: int) -> Meter:
        return self.find_meter(pk)

    def remove(self, item: Meter) -> None:
        delete_meter(item, by=self.user)

    def back_url(self, item: Meter) -> str:
        return reverse("meters:detail", args=[item.pk])

    def done_url(self, item: Meter) -> str:
        return reverse("core:list", args=["meters"])
