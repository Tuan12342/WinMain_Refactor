from __future__ import annotations

from decimal import Decimal
from pathlib import PurePath
from typing import Any, Self
from uuid import uuid4

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import DecimalField, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce, Extract
from django.utils import timezone

from apps.assets.scoping import SiteScopedQuerySet
from apps.core.model_fields import NOT_NEGATIVE, money_field, quantity_field
from apps.core.models import AuditedModel

from .field_locks import is_locked

MONEY = DecimalField(max_digits=24, decimal_places=2)
HOURS = DecimalField(max_digits=14, decimal_places=2)


def image_path(work_order: Any, filename: str) -> str:
    """Tên trên đĩa sinh ngẫu nhiên, chỉ giữ đuôi file."""
    suffix = PurePath(filename).suffix.lower()
    return f"work-orders/{timezone.now():%Y/%m}/{uuid4().hex}{suffix}"


def catalog_key(model: str, label: str) -> Any:
    return models.ForeignKey(
        model, models.PROTECT, null=True, blank=True, related_name="+", verbose_name=label
    )


def source_key(model: str, label: str) -> Any:
    """Thứ đã sinh ra phiếu. Nó bị xoá thì phiếu vẫn còn."""
    return models.ForeignKey(
        model,
        models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="work_orders",
        verbose_name=label,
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
    """Phiếu công việc. Tạo qua `services.create_work_order` để có mã."""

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
    repair_request = models.OneToOneField(
        "repair_requests.RepairRequest",
        models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="work_order",
        verbose_name="tham chiếu yêu cầu",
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

    # Không dùng ImageField: nội dung file được kiểm bằng `core.chatter.files`.
    image = models.FileField("hình ảnh", upload_to=image_path, blank=True)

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
    plan = models.ForeignKey(
        "planning.MaintenancePlan",
        models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="work_orders",
        verbose_name="kế hoạch",
    )
    time_rule = source_key("planning.TimeRule", "luật thời gian")
    meter_rule = source_key("planning.MeterRule", "luật thông số")
    event_rule = source_key("planning.EventRule", "luật sự kiện")
    # Xoá lần đọc nhập sai không được đụng tới phiếu; `meter_at_generation` vẫn còn.
    source_reading = source_key("meters.MeterReading", "lần đọc sinh ra phiếu")
    # Luật có thể chuyển sang thông số khác, và lần đọc có thể bị xoá, khi phiếu còn mở.
    source_meter = source_key("meters.Meter", "thông số sinh ra phiếu")
    source_event = source_key("assets.AssetEvent", "sự kiện sinh ra phiếu")
    generated_open = models.BooleanField(
        "luật sinh phiếu với trạng thái mở", default=False, editable=False
    )
    scheduled_for = models.DateTimeField("kỳ của luật", null=True, blank=True, editable=False)
    # Chưa đóng ở web cũ và chưa ai chuyển trạng thái ở web này; chuyển một lần là hết tồn (KB-12).
    is_backlog = models.BooleanField(
        "tồn từ web cũ", default=False, db_default=False, editable=False
    )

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
            # Chặn sinh trùng ở lớp cuối cùng. Phiếu không do luật sinh thì các cột này trống.
            models.UniqueConstraint(
                fields=["time_rule", "scheduled_for"], name="workorder_once_per_period"
            ),
            models.UniqueConstraint(
                fields=["meter_rule", "source_reading"], name="workorder_once_per_reading"
            ),
            models.UniqueConstraint(
                fields=["event_rule", "source_event"], name="workorder_once_per_event"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} · {self.name}"

    @property
    def planned_hours(self) -> Decimal | None:
        """`estimate_labor` của site cũ: số giờ giữa hai ngày dự kiến."""
        if self.planned_start is None or self.planned_end is None:
            return None
        seconds = Decimal((self.planned_end - self.planned_start).total_seconds())
        return round(seconds / 3600, 2)

    def accepts_files(self) -> bool:
        """Khối trao đổi hỏi trước khi cho đính kèm tài liệu."""
        return not is_locked("files", self.status.code)

    def redact_log(self, changes: Any, user: Any) -> None:
        """Khối trao đổi gọi trước khi hiện nhật ký."""
        from .redaction import redact_log

        redact_log(self, changes, user)


class WorkOrderLineQuerySet[M: models.Model](SiteScopedQuerySet[M]):
    asset_path = "work_order__asset"


class WorkOrderLine(AuditedModel):
    """Dòng con của phiếu; thấy phiếu thì thấy dòng. Bảng con khai `objects` riêng."""

    class Meta:
        abstract = True
        ordering = ["pk"]


def _product(amount: str, price: str) -> Any:
    return models.ExpressionWrapper(F(amount) * F(price), output_field=MONEY)


class WorkOrderTaskQuerySet(WorkOrderLineQuerySet["WorkOrderTask"]):
    def with_difference(self) -> Self:
        """`hours_difference` = thực tế − dự kiến; trống khi thiếu một trong hai."""
        return self.annotate(
            hours_difference=models.ExpressionWrapper(
                F("actual_hours") - F("estimate_hours"), output_field=HOURS
            )
        )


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

    objects = WorkOrderTaskQuerySet.as_manager()

    def __str__(self) -> str:
        return str(self.task)

    @property
    def done_label(self) -> str:
        return "Đã xong" if self.done else "Chưa xong"


class WorkOrderPartQuerySet(WorkOrderLineQuerySet["WorkOrderPart"]):
    def with_totals(self) -> Self:
        return self.annotate(
            planned_total=_product("quantity", "price"),
            actual_total=_product("actual_quantity", "price"),
        )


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

    objects = WorkOrderPartQuerySet.as_manager()

    def __str__(self) -> str:
        return str(self.part)

    @property
    def usage_label(self) -> str:
        return str(self.Usage(self.usage).label)


class WorkOrderCostQuerySet(WorkOrderLineQuerySet["WorkOrderCost"]):
    def with_totals(self) -> Self:
        return self.annotate(
            planned_total=_product("estimated_quantity", "estimated_price"),
            actual_total=_product("actual_quantity", "actual_price"),
        )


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

    objects = WorkOrderCostQuerySet.as_manager()

    def __str__(self) -> str:
        return self.name


class DowntimeQuerySet(WorkOrderLineQuerySet["DowntimeHistory"]):
    def with_hours(self) -> Self:
        seconds = Extract(F("downtime_to") - F("downtime_from"), "epoch")
        return self.annotate(
            downtime_hours=models.functions.Cast(seconds / Value(3600.0), output_field=HOURS)
        )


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

    objects = DowntimeQuerySet.as_manager()

    def __str__(self) -> str:
        return f"{self.work_order.code}: {timezone.localtime(self.downtime_from):%d-%m-%Y}"

    @property
    def void_label(self) -> str:
        return "Vô hiệu" if self.is_void else ""
