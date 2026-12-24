"""Nhật ký sinh phiếu và dấu hiệu còn sống của bộ định thời. Import từ `models.py`."""

from __future__ import annotations

from typing import Any, ClassVar

from django.db import models
from django.db.models import Q

from apps.assets.scoping import SiteScopedQuerySet

MAX_ATTEMPTS = 5


class GenerationLogQuerySet(SiteScopedQuerySet["GenerationLog"]):
    asset_path = "plan__asset"

    def failing(self) -> Any:
        return self.filter(result=GenerationLog.Result.FAILED)

    def exhausted(self) -> Any:
        """Hết lượt tự thử lại, cần người xem."""
        return self.failing().filter(attempts__gte=MAX_ATTEMPTS)


class GenerationLog(models.Model):
    """Một cặp (luật, nguồn) và kết quả của nó. Thử lại thì cập nhật dòng cũ.

    Lưu id và tên luật chứ không lưu khoá ngoại: người dùng hay lập luật dùng một lần rồi xoá.
    """

    class Kind(models.TextChoices):
        TIME = "time", "Thời gian"
        METER = "meter", "Thông số"
        EVENT = "event", "Sự kiện"

    class Result(models.TextChoices):
        CREATED = "created", "Đã sinh phiếu"
        SKIPPED = "skipped", "Không sinh"
        FAILED = "failed", "Lỗi"

    SOURCES: ClassVar[dict[str, str]] = {
        "time": "scheduled_for",
        "meter": "reading",
        "event": "event",
    }

    plan = models.ForeignKey(
        "planning.MaintenancePlan", models.CASCADE, related_name="logs", verbose_name="kế hoạch"
    )
    kind = models.CharField("loại luật", max_length=8, choices=Kind)
    rule_id = models.PositiveBigIntegerField("id luật")
    rule_name = models.CharField("luật", max_length=255)
    scheduled_for = models.DateTimeField("kỳ", null=True)
    reading = models.ForeignKey(
        "meters.MeterReading",
        models.SET_NULL,
        null=True,
        related_name="+",
        verbose_name="lần đọc",
    )
    event = models.ForeignKey(
        "assets.AssetEvent",
        models.SET_NULL,
        null=True,
        related_name="+",
        verbose_name="sự kiện",
    )
    counted_before = models.DecimalField(
        "luật đã tính tới trước đó", max_digits=18, decimal_places=3, null=True
    )
    """`MeterRule.counted_from` trước khi sinh phiếu này, để sửa lần đọc gõ nhầm thì quay lại."""
    result = models.CharField("kết quả", max_length=8, choices=Result)
    reason = models.TextField("lý do", blank=True)
    work_order = models.ForeignKey(
        "workorders.WorkOrder",
        models.SET_NULL,
        null=True,
        related_name="+",
        verbose_name="phiếu",
    )
    attempts = models.PositiveSmallIntegerField("số lần thử", default=1)
    created_at = models.DateTimeField("lần đầu", auto_now_add=True)
    updated_at = models.DateTimeField("lần cuối", auto_now=True, db_index=True)

    objects = GenerationLogQuerySet.as_manager()

    class Meta:
        verbose_name = "nhật ký sinh phiếu"
        verbose_name_plural = "nhật ký sinh phiếu"
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "rule_id", source], name=f"generationlog_once_per_{source}"
            )
            for source in ("scheduled_for", "reading", "event")
        ]
        indexes = [
            models.Index(
                fields=["attempts"], condition=Q(result="failed"), name="generationlog_failed"
            )
        ]

    def __str__(self) -> str:
        return f"{self.rule_name}: {self.result_label}"

    @property
    def kind_label(self) -> str:
        return str(self.Kind(self.kind).label)

    @property
    def result_label(self) -> str:
        return str(self.Result(self.result).label)


class SchedulerHeartbeat(models.Model):
    """Đúng một dòng: lần gần nhất bộ định thời chạy xong một lượt. Web đọc để cảnh báo."""

    ONLY_ID = 1

    beat_at = models.DateTimeField("lượt chạy gần nhất")

    class Meta:
        verbose_name = "nhịp của bộ định thời"
        verbose_name_plural = "nhịp của bộ định thời"
        constraints = [
            models.CheckConstraint(condition=Q(pk=1), name="scheduler_heartbeat_single_row")
        ]

    def __str__(self) -> str:
        return str(self.beat_at)
