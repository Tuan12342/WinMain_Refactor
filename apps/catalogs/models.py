from __future__ import annotations

from django.core.validators import MinValueValidator
from django.db import models

from apps.core.model_fields import money_field, quantity_field
from apps.core.models import AuditedModel


class FixedCatalogItem(AuditedModel):
    """Danh mục do hệ thống đặt sẵn. `code` bằng id của site cũ, code nghiệp vụ so theo số này."""

    code = models.PositiveSmallIntegerField("mã", unique=True, editable=False)
    name = models.CharField("tên", max_length=128)
    description = models.TextField("mô tả", blank=True)

    class Meta:
        abstract = True
        ordering = ["code"]

    def __str__(self) -> str:
        return self.name


class WorkOrderStatus(FixedCatalogItem):
    class Meta(FixedCatalogItem.Meta):
        verbose_name = "trạng thái phiếu"
        verbose_name_plural = "trạng thái phiếu"


class MaintenanceType(FixedCatalogItem):
    class Meta(FixedCatalogItem.Meta):
        verbose_name = "loại bảo trì"
        verbose_name_plural = "loại bảo trì"


class CatalogItem(AuditedModel):
    """Danh mục người dùng tự quản lý. Mã, tên không duy nhất vì dữ liệu cũ có trùng."""

    code = models.CharField("mã", max_length=64, blank=True)
    name = models.CharField("tên", max_length=255)
    description = models.TextField("mô tả", blank=True)
    active = models.BooleanField("đang dùng", default=True)

    class Meta:
        abstract = True
        ordering = ["name", "pk"]

    def __str__(self) -> str:
        return self.name


class Priority(CatalogItem):
    value = models.PositiveSmallIntegerField(
        "thứ tự", default=2, help_text="Số nhỏ là gấp hơn; 0 là cao nhất."
    )

    class Meta(CatalogItem.Meta):
        verbose_name = "mức ưu tiên"
        verbose_name_plural = "mức ưu tiên"
        ordering = ["value", "pk"]


class ErrorType(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "loại lỗi/mảng bảo trì"
        verbose_name_plural = "loại lỗi/mảng bảo trì"


class ErrorLevel(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "mức độ lỗi"
        verbose_name_plural = "mức độ lỗi"


class DowntimeType(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "loại ngừng máy"
        verbose_name_plural = "loại ngừng máy"


class WorkOrderType(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "loại WO"
        verbose_name_plural = "loại WO"


class MiscCostType(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "loại chi phí"
        verbose_name_plural = "loại chi phí"


class EventType(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "loại sự kiện/sự cố"
        verbose_name_plural = "loại sự kiện/sự cố"


class PhaseArising(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "công đoạn phát sinh"
        verbose_name_plural = "công đoạn phát sinh"


class Uom(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "đơn vị tính"
        verbose_name_plural = "đơn vị tính"


class Partner(CatalogItem):
    """Nhà sản xuất, nhà cung cấp."""

    class Meta(CatalogItem.Meta):
        verbose_name = "đối tác"
        verbose_name_plural = "đối tác"


class Part(CatalogItem):
    uom = models.ForeignKey(
        Uom, models.PROTECT, null=True, blank=True, related_name="parts", verbose_name="ĐVT"
    )
    price = models.DecimalField(
        "giá", max_digits=18, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )

    class Meta(CatalogItem.Meta):
        verbose_name = "vật tư"
        verbose_name_plural = "vật tư"


class Task(CatalogItem):
    method = models.CharField("phương thức", max_length=255, blank=True)
    expected_results = models.TextField("kết quả mong đợi", blank=True)
    estimate_hours = models.DecimalField(
        "thời gian dự kiến (giờ)",
        max_digits=8,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    class Meta(CatalogItem.Meta):
        verbose_name = "công việc"
        verbose_name_plural = "công việc"


class TaskGroup(CatalogItem):
    tasks = models.ManyToManyField(
        Task, blank=True, related_name="groups", verbose_name="công việc trong nhóm"
    )

    class Meta(CatalogItem.Meta):
        verbose_name = "nhóm công việc"
        verbose_name_plural = "nhóm công việc"


class Bom(CatalogItem):
    """Danh sách vật tư mẫu, dùng để điền vật tư cho nhiều tài sản cùng loại."""

    class Meta(CatalogItem.Meta):
        verbose_name = "BOM"
        verbose_name_plural = "BOM"


class BomLine(AuditedModel):
    bom = models.ForeignKey(Bom, models.CASCADE, related_name="lines")
    part = models.ForeignKey(Part, models.PROTECT, related_name="+", verbose_name="vật tư")
    quantity = quantity_field("SL dự kiến")
    price = money_field("giá")
    uom = models.ForeignKey(
        Uom, models.PROTECT, null=True, blank=True, related_name="+", verbose_name="ĐVT"
    )

    class Meta:
        verbose_name = "vật tư của BOM"
        verbose_name_plural = "vật tư của BOM"
        ordering = ["pk"]

    def __str__(self) -> str:
        return str(self.part)
