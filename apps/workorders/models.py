from __future__ import annotations

from decimal import Decimal
from typing import Any, Self

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import DecimalField, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from apps.assets.scoping import SiteScopedQuerySet
from apps.core.models import AuditedModel

NOT_NEGATIVE = [MinValueValidator(0)]
MONEY = DecimalField(max_digits=24, decimal_places=2)


def catalog_key(model: str, label: str) -> Any:
    return models.ForeignKey(
        model, models.PROTECT, null=True, blank=True, related_name="+", verbose_name=label
    )


def money_field(label: str) -> Any:
    return models.DecimalField(
        label, max_digits=18, decimal_places=2, default=0, validators=NOT_NEGATIVE
    )


def quantity_field(label: str) -> Any:
    return models.DecimalField(
        label, max_digits=14, decimal_places=3, default=0, validators=NOT_NEGATIVE
    )


def hours_field(label: str) -> Any:
    return models.DecimalField(
        label, max_digits=10, decimal_places=2, null=True, blank=True, validators=NOT_NEGATIVE
    )


class WorkOrderQuerySet(SiteScopedQuerySet["WorkOrder"]):
    def with_costs(self) -> Self:
        """Thêm `estimated_cost`, `actual_cost` = vật tư + chi phí khác. Không lưu vào bảng."""
        return self.annotate(
            estimated_cost=_line_sum(WorkOrderPart, "quantity", "price")
            + _line_sum(WorkOrderCost, "estimated_quantity", "estimated_price"),
            actual_cost=_line_sum(WorkOrderPart, "actual_quantity", "price")
            + _line_sum(WorkOrderCost, "actual_quantity", "actual_price"),
        )


def _line_sum(model: type[models.Model], amount: str, price: str) -> Coalesce:
    lines = (
        model._default_manager.filter(work_order=OuterRef("pk"))
        .order_by()
        .values("work_order")
        .annotate(total=Sum(F(amount) * F(price), output_field=MONEY))
        .values("total")
    )
    return Coalesce(Subquery(lines), Value(Decimal(0)), output_field=MONEY)


class WorkOrder(AuditedModel):
    """Phiếu công việc. Tạo qua `services.create_work_order` để có mã.

    Liên kết tới yêu cầu, thông số, kế hoạch và luật được thêm ở phase 6, 7, 8.
    """

    code = models.CharField("mã", max_length=32, unique=True, editable=False)
    name = models.CharField("tên", max_length=255)
    asset = models.ForeignKey(
        "assets.Asset", models.PROTECT, related_name="work_orders", verbose_name="tài sản"
    )
    related_assets = models.ManyToManyField(
        "assets.Asset",
        blank=True,
        related_name="related_work_orders",
        verbose_name="tài sản liên quan",
    )
    status = models.ForeignKey(
        "catalogs.WorkOrderStatus",
        models.PROTECT,
        related_name="work_orders",
        verbose_name="trạng thái",
    )
    progress = models.DecimalField(
        "tiến độ (%)",
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )

    maintenance_type = catalog_key("catalogs.MaintenanceType", "loại bảo trì")
    priority = catalog_key("catalogs.Priority", "độ ưu tiên")
    error_type = catalog_key("catalogs.ErrorType", "loại lỗi/mảng bảo trì")
    error_level = catalog_key("catalogs.ErrorLevel", "mức độ lỗi")
    work_order_type = catalog_key("catalogs.WorkOrderType", "loại WO")
    downtime_type = catalog_key("catalogs.DowntimeType", "loại ngừng máy")
    project = catalog_key("assets.Project", "dự án")
    assignee = catalog_key("accounts.Employee", "người giải quyết")
    approver = catalog_key(settings.AUTH_USER_MODEL, "người nghiệm thu")
    supplier = catalog_key("catalogs.Partner", "nhà cung cấp")

    overview = models.TextField("tổng quan", blank=True)
    description = models.TextField("hướng dẫn công việc", blank=True)
    planned_start = models.DateTimeField(
        "ngày bắt đầu dự kiến", null=True, blank=True, db_index=True
    )
    planned_end = models.DateTimeField(
        "ngày kết thúc dự kiến", null=True, blank=True, db_index=True
    )
    actual_start = models.DateTimeField("ngày bắt đầu thực tế", null=True, blank=True)
    actual_end = models.DateTimeField("ngày kết thúc thực tế", null=True, blank=True)

    records_downtime = models.BooleanField("tự động liên kết lịch sử dừng máy", default=False)
    records_breakdown_analysis = models.BooleanField(
        "tự động liên kết báo cáo phân tích máy hư", default=False
    )
    downtime_from = models.DateTimeField("ngày bắt đầu dừng máy", null=True, blank=True)
    downtime_to = models.DateTimeField("ngày kết thúc dừng máy", null=True, blank=True)
    repair_time = hours_field("thời gian sửa")

    completion_notes = models.TextField("ghi chú hoàn thành công việc", blank=True)
    problem = models.TextField("sự cố", blank=True)
    cause = models.TextField("nguyên nhân", blank=True)
    solution = models.TextField("giải pháp", blank=True)

    task_groups = models.ManyToManyField(
        "catalogs.TaskGroup", blank=True, related_name="+", verbose_name="nhóm công việc"
    )
    email_recipients = models.ManyToManyField(
        "accounts.Employee", blank=True, related_name="+", verbose_name="người nhận email"
    )

    meter_at_generation = models.DecimalField(
        "thông số đạt (khi sinh phiếu)", max_digits=18, decimal_places=3, null=True, blank=True
    )
    meter_when_done = models.DecimalField(
        "thông số khi thực hiện", max_digits=18, decimal_places=3, null=True, blank=True
    )
    meter_frequency = models.DecimalField(
        "theo chu kỳ/tần suất", max_digits=18, decimal_places=3, null=True, blank=True
    )
    generated_open = models.BooleanField(
        "luật sinh phiếu với trạng thái mở", default=False, editable=False
    )
    scheduled_for = models.DateTimeField("kỳ của luật", null=True, blank=True, editable=False)

    objects = WorkOrderQuerySet.as_manager()

    class Meta:
        verbose_name = "phiếu công việc"
        verbose_name_plural = "phiếu công việc"
        constraints = [
            models.CheckConstraint(
                condition=Q(actual_end__gte=F("actual_start"))
                | Q(actual_start__isnull=True)
                | Q(actual_end__isnull=True),
                name="workorder_actual_end_after_start",
                violation_error_message="Ngày kết thúc thực tế phải sau ngày bắt đầu.",
            ),
            models.CheckConstraint(
                condition=Q(downtime_to__gte=F("downtime_from"))
                | Q(downtime_from__isnull=True)
                | Q(downtime_to__isnull=True),
                name="workorder_downtime_end_after_start",
                violation_error_message="Ngày kết thúc dừng máy phải sau ngày bắt đầu.",
            ),
            models.CheckConstraint(
                condition=Q(progress__gte=0, progress__lte=100), name="workorder_progress_percent"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} · {self.name}"


class WorkOrderLineQuerySet[M: models.Model](SiteScopedQuerySet[M]):
    asset_path = "work_order__asset"


class WorkOrderLine(AuditedModel):
    """Dòng con của phiếu; thấy phiếu thì thấy dòng."""

    objects = WorkOrderLineQuerySet.as_manager()

    class Meta:
        abstract = True
        ordering = ["pk"]


class WorkOrderTask(WorkOrderLine):
    work_order = models.ForeignKey(WorkOrder, models.CASCADE, related_name="tasks")
    task = models.ForeignKey(
        "catalogs.Task", models.PROTECT, related_name="+", verbose_name="công việc"
    )
    description = models.TextField("mô tả công việc", blank=True)
    method = models.CharField("phương thức", max_length=255, blank=True)
    expected_results = models.TextField("kết quả mong đợi", blank=True)
    assignee = catalog_key("accounts.Employee", "người giải quyết")
    estimate_hours = hours_field("thời gian dự kiến")
    actual_hours = hours_field("thời gian thực tế")
    done = models.BooleanField("đã xong", default=False)

    class Meta(WorkOrderLine.Meta):
        verbose_name = "công việc của phiếu"
        verbose_name_plural = "công việc của phiếu"

    def __str__(self) -> str:
        return str(self.task)


class WorkOrderPart(WorkOrderLine):
    class Usage(models.TextChoices):
        PLANNED = "is_planning", "Trong kế hoạch"
        USED = "is_used", "Đã lắp đặt"

    work_order = models.ForeignKey(WorkOrder, models.CASCADE, related_name="parts")
    part = models.ForeignKey(
        "catalogs.Part", models.PROTECT, related_name="+", verbose_name="vật tư"
    )
    quantity = quantity_field("SL")
    actual_quantity = quantity_field("SL thực tế")
    price = money_field("giá")
    uom = catalog_key("catalogs.Uom", "ĐVT")
    installed_at = models.DateTimeField("ngày lắp đặt", null=True, blank=True)
    assignee = catalog_key("accounts.Employee", "người giải quyết")
    partner_name = models.CharField("đối tác", max_length=255, blank=True)
    description = models.CharField("mô tả", max_length=255, blank=True)
    usage = models.CharField(
        "tình trạng vật tư", max_length=16, choices=Usage, default=Usage.PLANNED
    )

    class Meta(WorkOrderLine.Meta):
        verbose_name = "vật tư của phiếu"
        verbose_name_plural = "vật tư của phiếu"

    def __str__(self) -> str:
        return str(self.part)


class WorkOrderCost(WorkOrderLine):
    work_order = models.ForeignKey(WorkOrder, models.CASCADE, related_name="costs")
    name = models.CharField("tên", max_length=255)
    cost_type = catalog_key("catalogs.MiscCostType", "loại chi phí")
    description = models.TextField("mô tả", blank=True)
    estimated_quantity = quantity_field("SL dự kiến")
    estimated_price = money_field("đơn giá dự kiến")
    actual_quantity = quantity_field("SL thực tế")
    actual_price = money_field("đơn giá thực tế")

    class Meta(WorkOrderLine.Meta):
        verbose_name = "chi phí khác của phiếu"
        verbose_name_plural = "chi phí khác của phiếu"

    def __str__(self) -> str:
        return self.name


class DowntimeHistory(WorkOrderLine):
    """Lịch sử dừng máy. Mỗi phiếu tối đa một dòng; mở lại phiếu thì dòng bị vô hiệu (KB-02)."""

    work_order = models.OneToOneField(WorkOrder, models.PROTECT, related_name="downtime")
    downtime_from = models.DateTimeField("ngày bắt đầu dừng máy")
    downtime_to = models.DateTimeField("ngày kết thúc dừng máy")
    repair_time = hours_field("thời gian sửa")
    cause = models.TextField("nguyên nhân", blank=True)
    solution = models.TextField("cách khắc phục", blank=True)
    assignee = catalog_key("accounts.Employee", "người giải quyết")
    is_void = models.BooleanField("vô hiệu", default=False)

    class Meta(WorkOrderLine.Meta):
        verbose_name = "lịch sử dừng máy"
        verbose_name_plural = "lịch sử dừng máy"
        constraints = [
            models.CheckConstraint(
                condition=Q(downtime_to__gte=F("downtime_from")),
                name="downtime_end_after_start",
                violation_error_message="Ngày kết thúc dừng máy phải sau ngày bắt đầu.",
            )
        ]

    def __str__(self) -> str:
        return f"{self.work_order.code}: {self.downtime_from:%d-%m-%Y}"
