"""Nhập nhiều thông số một lượt; sửa và xoá lần đọc."""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.assets.scoping import visible_assets
from apps.core.forms import saved
from apps.core.stale import original_values
from apps.planning.notices import tell_generated

from .base_views import ConfirmDeleteView, MeterPageView
from .forms import EntryForm, ReadingForm
from .models import MeterReading
from .panels import ADD_READING, FIX_READING, asset_meters, reading_url
from .services import delete_reading, lock_meters


class EntryView(MeterPageView):
    """Nhập một lượt các thông số đang dùng của một tài sản."""

    permission = ADD_READING

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        self.load(pk)
        return self.show(EntryForm(meters=self.meters, user=self.user))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        self.load(pk)
        form = EntryForm(request.POST, meters=self.meters, user=self.user)
        if not form.is_valid():
            return self.show(form)
        try:
            readings = form.save()
        except ValidationError:
            return self.show(form)
        messages.success(request, f"Đã ghi {len(readings)} lần đọc.")
        tell_generated(request, readings)
        return redirect("meters:entry", pk)

    def load(self, pk: int) -> None:
        self.asset = get_object_or_404(visible_assets(self.user), pk=pk)
        self.meters = [meter for meter in asset_meters(self.asset) if meter.enabled]

    def show(self, form: EntryForm) -> HttpResponse:
        context = {
            "asset": self.asset,
            "form": form,
            "back_url": f"{reverse('assets:detail', args=[self.asset.pk])}?tab=events",
        }
        return render(self.request, "meters/entry.html", context)


class ReadingView(MeterPageView):
    """Từ danh sách lịch sử tới đúng dòng trên trang thông số."""

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        return redirect(reading_url(self.find_reading(pk)))


class ReadingUpdateView(MeterPageView):
    permission = FIX_READING

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        return self.show(pk, self.make_form(pk))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        reading = self.find_reading(pk)
        with transaction.atomic():
            lock_meters([reading.meter_id])
            form = self.merged(lambda data=None: self.make_form(pk, data))
            done = saved(form)
        if done is None:
            return self.show(pk, form)
        messages.success(request, "Đã sửa lần đọc và tính lại chênh lệch.")
        return redirect(reading_url(reading))

    def make_form(self, pk: int, data: Any = None) -> ReadingForm:
        return ReadingForm(data, user=self.user, instance=self.find_reading(pk))

    def show(self, pk: int, form: ReadingForm) -> HttpResponse:
        reading = self.find_reading(pk)
        return self.show_form(
            form,
            f"Sửa lần đọc {reading.meter.name}",
            reading_url(reading),
            reverse("meters:reading_delete", args=[pk]),
            original_values(self.make_form(pk)),
        )


class ReadingDeleteView(ConfirmDeleteView):
    permission = FIX_READING
    noun = "lần đọc"

    def find(self, pk: int) -> MeterReading:
        return self.find_reading(pk)

    def remove(self, item: MeterReading) -> None:
        delete_reading(item, by=self.user)

    def back_url(self, item: MeterReading) -> str:
        return reading_url(item)

    def done_url(self, item: MeterReading) -> str:
        return reverse("meters:detail", args=[item.meter_id])
