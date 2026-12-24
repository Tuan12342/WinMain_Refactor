from __future__ import annotations

from typing import Any

from django.db import models
from django.db.models import F, Q

from apps.assets.scoping import SiteScopedQuerySet
from apps.core.model_fields import money_field, quantity_field
from apps.core.models import AuditedModel
from apps.workorders.models import catalog_key

from .states import State, StateBadge, is_locked


class RepairRequestQuerySet(SiteScopedQuerySet["RepairRequest"]):
    pass


class RepairRequest(AuditedModel):
    """Yêu cầu sửa chữa. Phiếu sinh ra từ nó nằm ở `WorkOrder.repair_request`."""

    code = models.CharField("mã", max_length=64, blank=True)
    name = models.CharField("tên", max_length=255)
    asset = models.ForeignKey(
        "assets.Asset", models.PROTECT, related_name="repair_requests", verbose_name="tài sản"
    )
    related_assets = models.ManyToManyField(
        "assets.Asset",
        blank=True,
        related_name="related_repair_requests",
        verbose_name="tài sản liên quan",
    )
    state = models.CharField(
        "tình trạng", max_length=16, choices=State, default=State.DRAFT, db_index=True
    )
    arising_at = models.DateTimeField("ngày phát sinh", db_index=True)
    detected_by = models.ForeignKey(
        "accounts.Employee", models.PROTECT, related_name="+", verbose_name="người phát hiện"
    )
    error_type = models.ForeignKey(
        "catalogs.ErrorType",
        models.PROTECT,
        related_name="+",
        verbose_name="loại lỗi/mảng bảo trì",
    )
    priority = catalog_key("catalogs.Priority", "độ ưu tiên")
    detail = models.TextField("nội dung bất thường")
    downtime_from = models.DateTimeField("ngày bắt đầu dừng máy", null=True, blank=True)
    downtime_to = models.DateTimeField("ngày kết thúc dừng máy", null=True, blank=True)

    assignee = catalog_key("accounts.Employee", "người giải quyết")
    planned_start = models.DateTimeField("ngày bắt đầu dự kiến", null=True, blank=True)
    planned_end = models.DateTimeField("ngày kết thúc dự kiến", null=True, blank=True)
    guidance = models.TextField("hướng dẫn công việc", blank=True)
    treatment_notes = models.TextField("ý kiến xử lý", blank=True)
    email_recipients = models.ManyToManyField(
        "accounts.Employee", blank=True, related_name="+", verbose_name="thông báo qua email"
    )

    objects = RepairRequestQuerySet.as_manager()

    class Meta:
        verbose_name = "yêu cầu sửa chữa"
        verbose_name_plural = "yêu cầu sửa chữa"
        constraints = [
            models.CheckConstraint(
                condition=Q(downtime_to__gte=F("downtime_from"))
                | Q(downtime_from__isnull=True)
                | Q(downtime_to__isnull=True),
                name="repairrequest_downtime_end_after_start",
                violation_error_message="Ngày kết thúc dừng máy phải sau ngày bắt đầu.",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def state_badge(self) -> StateBadge:
        return StateBadge(self.state, str(State(self.state).label))

    def accepts_files(self) -> bool:
        """Khối trao đổi hỏi trước khi cho đính kèm tài liệu."""
        return not is_locked("files", self.state)

    def redact_log(self, changes: Any, user: Any) -> None:
        """Khối trao đổi gọi trước khi hiện nhật ký."""
        from apps.workorders.redaction import redact_log

        redact_log(self, changes, user)


class RepairRequestPartQuerySet(SiteScopedQuerySet["RepairRequestPart"]):
    asset_path = "repair_request__asset"


class RepairRequestPart(AuditedModel):
    """Vật tư người bảo trì dự tính; được chép sang phiếu làm vật tư dự kiến."""

    repair_request = models.ForeignKey(RepairRequest, models.CASCADE, related_name="parts")
    part = models.ForeignKey(
        "catalogs.Part", models.PROTECT, related_name="+", verbose_name="vật tư"
    )
    quantity = quantity_field("SL")
    price = money_field("giá")
    uom = catalog_key("catalogs.Uom", "ĐVT")

    objects = RepairRequestPartQuerySet.as_manager()

    class Meta:
        ordering = ["pk"]
        verbose_name = "vật tư của yêu cầu"
        verbose_name_plural = "vật tư của yêu cầu"

    def __str__(self) -> str:
        return str(self.part)
