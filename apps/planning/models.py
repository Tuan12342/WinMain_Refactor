from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models

from apps.assets.scoping import SiteScopedQuerySet
from apps.core.model_fields import money_field, quantity_field
from apps.core.models import AuditedModel


def optional_key(model: str, label: str) -> Any:
    return models.ForeignKey(
        model, models.PROTECT, null=True, blank=True, related_name="+", verbose_name=label
    )


class OrderContent(AuditedModel):
    """Những gì được chép sang phiếu, có ở cả kế hoạch lẫn từng luật.

    Trên luật, ô để trống nghĩa là lấy của kế hoạch. Xem `builder.effective`.
    """

    assignee = optional_key("accounts.Employee", "người giải quyết")
    approver = optional_key(settings.AUTH_USER_MODEL, "người nghiệm thu")
    work_order_type = optional_key("catalogs.WorkOrderType", "loại WO")
    priority = optional_key("catalogs.Priority", "độ ưu tiên")
    project = optional_key("assets.Project", "dự án")
    error_type = optional_key("catalogs.ErrorType", "loại lỗi/mảng bảo trì")
    completion_days = models.PositiveSmallIntegerField(
        "số ngày hoàn thành dự kiến",
        null=True,
        blank=True,
        validators=[MaxValueValidator(3650)],
    )
    overview = models.TextField("tổng quan", blank=True)
    description = models.TextField("hướng dẫn công việc", blank=True)
    tasks = models.ManyToManyField(
        "catalogs.Task", blank=True, related_name="+", verbose_name="công việc"
    )
    task_groups = models.ManyToManyField(
        "catalogs.TaskGroup", blank=True, related_name="+", verbose_name="nhóm công việc"
    )

    class Meta:
        abstract = True


class MaintenancePlanQuerySet(SiteScopedQuerySet["MaintenancePlan"]):
    pass


class MaintenancePlan(OrderContent):
    """Kế hoạch bảo trì. Ghi qua `services.py`: ở đó việc sửa lịch gỡ duyệt kế hoạch (KB-08)."""

    name = models.CharField("tên", max_length=255)
    code = models.CharField("mã", max_length=64, blank=True)
    asset = models.ForeignKey(
        "assets.Asset", models.PROTECT, related_name="plans", verbose_name="tài sản"
    )
    related_assets = models.ManyToManyField(
        "assets.Asset", blank=True, related_name="related_plans", verbose_name="tài sản liên quan"
    )
    email_recipients = models.ManyToManyField(
        "accounts.Employee", blank=True, related_name="+", verbose_name="người nhận email"
    )
    admin_note = models.TextField("ghi chú của quản trị", blank=True)
    approved = models.BooleanField("đã duyệt", default=False, editable=False, db_index=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.PROTECT,
        null=True,
        editable=False,
        related_name="+",
        verbose_name="người duyệt",
    )
    approved_at = models.DateTimeField("ngày duyệt", null=True, editable=False)

    objects = MaintenancePlanQuerySet.as_manager()

    class Meta:
        verbose_name = "kế hoạch bảo trì"
        verbose_name_plural = "kế hoạch bảo trì"

    def __str__(self) -> str:
        return f"{self.code} · {self.name}" if self.code else self.name

    def redact_log(self, changes: Any, user: Any) -> None:
        """Khối trao đổi gọi trước khi hiện nhật ký: tên cũ có thể thuộc Site khác."""
        from apps.workorders.redaction import redact_log

        redact_log(self, changes, user)

    @property
    def approved_label(self) -> str:
        return "Đã duyệt" if self.approved else "Chưa duyệt"


class PartLine(AuditedModel):
    part = models.ForeignKey(
        "catalogs.Part", models.PROTECT, related_name="+", verbose_name="vật tư"
    )
    quantity = quantity_field("SL")
    price = money_field("giá")
    uom = optional_key("catalogs.Uom", "ĐVT")

    class Meta:
        abstract = True
        ordering = ["pk"]

    def __str__(self) -> str:
        return str(self.part)


class PlanPartQuerySet(SiteScopedQuerySet["PlanPart"]):
    asset_path = "plan__asset"


class PlanPart(PartLine):
    plan = models.ForeignKey(MaintenancePlan, models.CASCADE, related_name="parts")

    objects = PlanPartQuerySet.as_manager()

    class Meta(PartLine.Meta):
        verbose_name = "vật tư của kế hoạch"
        verbose_name_plural = "vật tư của kế hoạch"


# Django chỉ tìm bảng trong `models`, nên các file còn lại được nạp ở đây.
from .log_models import GenerationLog, SchedulerHeartbeat  # noqa: E402
from .rule_models import EventRule, MeterRule, RulePart, TimeRule  # noqa: E402

__all__ = [
    "EventRule",
    "GenerationLog",
    "MaintenancePlan",
    "MeterRule",
    "PlanPart",
    "RulePart",
    "SchedulerHeartbeat",
    "TimeRule",
]
