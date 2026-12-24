from __future__ import annotations

from collections.abc import Iterable

from django.contrib import messages
from django.http import HttpRequest

from apps.meters.models import MeterReading

from .models import GenerationLog


def tell_generated(request: HttpRequest, readings: Iterable[MeterReading]) -> None:
    """Báo ngay cho người vừa nhập thông số biết luật bảo trì đã sinh phiếu hay bị lỗi."""
    logs = GenerationLog.objects.filter(reading__in=list(readings)).select_related("work_order")
    for log in logs.order_by("pk"):
        if log.result == log.Result.CREATED and log.work_order:
            messages.success(
                request, f"Luật “{log.rule_name}” đã sinh phiếu {log.work_order.code}."
            )
        elif log.result == log.Result.FAILED:
            text = f"Luật “{log.rule_name}” chưa sinh được phiếu. Hệ thống sẽ tự thử lại."
            messages.error(request, text)
