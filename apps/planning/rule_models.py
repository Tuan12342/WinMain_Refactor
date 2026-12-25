"""Ba loại luật sinh phiếu. Import từ `models.py`."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any, ClassVar

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from apps.assets.scoping import SiteScopedQuerySet
from apps.core.formats import format_number

from .models import MaintenancePlan, OrderContent, PartLine
from .schedule import Interval, TimeRuleData

if TYPE_CHECKING:
    from apps.assets.models import Asset


class RuleQuerySet[M: models.Model](SiteScopedQuerySet[M]):
    """Thấy kế hoạch thì thấy luật."""

    asset_path = "plan__asset"

    def generating(self) -> Any:
        """Luật được phép sinh phiếu. Công tắc chung thì nơi gọi tự kiểm."""
        return self.filter(active=True, plan__approved=True)

    def with_target(self) -> Any:
        """Kèm tài sản của phiếu và trạng thái của nó; chỉ cho luật thời gian."""
        return self.select_related("asset__status", "plan__asset__status")


class Rule(OrderContent):
    kind: ClassVar[str]
    schedule_fields: ClassVar[tuple[str, ...]]
    """Sửa ô nào trong số này thì phiếu sinh ra lúc khác, nơi khác: kế hoạch phải duyệt lại."""
    plan_id: int

    plan: models.ForeignKey[Any, Any] = models.ForeignKey(
        MaintenancePlan, models.CASCADE, related_name="%(class)ss", verbose_name="kế hoạch"
    )
    name = models.CharField("tên", max_length=255)
    active = models.BooleanField("đang bật", default=True)
    generate_open = models.BooleanField(
        "sinh phiếu với trạng thái Mở",
        default=False,
        help_text="Tắt thì phiếu chờ kiểm tra trước khi mở.",
    )

    class Meta:
        abstract = True
        ordering = ["pk"]

    def __str__(self) -> str:
        return self.name

    @property
    def target(self) -> Asset:
        """Tài sản của phiếu sinh ra."""
        raise NotImplementedError

    @property
    def condition(self) -> str:
        """Điều kiện sinh phiếu, viết thành câu."""
        raise NotImplementedError

    @property
    def public_condition(self) -> str:
        """Như trên nhưng không có tên thuộc riêng một Site; dùng cho nhật ký và người Site khác."""
        return self.condition


class TimeRuleQuerySet(RuleQuerySet["TimeRule"]):
    pass


class TimeRule(Rule):
    kind = "time"
    schedule_fields = (
        "asset",
        "active",
        "generate_open",
        "anchor_at",
        "frequency",
        "unit",
        "periods_ahead",
        "end_at",
        "is_floating",
    )

    asset = models.ForeignKey(
        "assets.Asset",
        models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="tài sản",
        help_text="Để trống thì lấy tài sản của kế hoạch.",
    )
    anchor_at = models.DateTimeField("ngày bắt đầu")
    frequency = models.PositiveSmallIntegerField(
        "tần suất", validators=[MinValueValidator(1), MaxValueValidator(1000)]
    )
    unit = models.CharField("đơn vị", max_length=8, choices=Interval, default=Interval.WEEKS)
    periods_ahead = models.PositiveSmallIntegerField(
        "số kỳ sinh trước",
        default=0,
        validators=[MaxValueValidator(60)],
        help_text="1 nghĩa là phiếu của kỳ tới được tạo sớm một kỳ.",
    )
    end_at = models.DateTimeField(
        "ngày hết hạn", null=True, blank=True, help_text="Để trống là không giới hạn."
    )
    is_floating = models.BooleanField(
        "lịch động",
        default=False,
        help_text="Kỳ kế tiếp tính từ ngày làm xong phiếu trước; phiếu chưa đóng thì chưa sinh.",
    )
    next_due = models.DateTimeField("kỳ kế tiếp", null=True, editable=False)
    last_scheduled_for = models.DateTimeField("kỳ đã sinh gần nhất", null=True, editable=False)
    finished_at = models.DateTimeField("lúc xong phiếu trước", null=True, editable=False)

    objects = TimeRuleQuerySet.as_manager()

    class Meta(Rule.Meta):
        verbose_name = "luật thời gian"
        verbose_name_plural = "luật thời gian"
        constraints = [
            models.CheckConstraint(condition=Q(frequency__gte=1), name="timerule_frequency"),
        ]

    @property
    def target(self) -> Asset:
        return self.asset or self.plan.asset

    @property
    def data(self) -> TimeRuleData:
        return TimeRuleData(
            self.anchor_at,
            self.frequency,
            Interval(self.unit),
            self.periods_ahead,
            self.end_at,
            self.is_floating,
            self.next_due,
            self.last_scheduled_for,
        )

    @property
    def condition(self) -> str:
        text = f"Mỗi {self.frequency} {Interval(self.unit).label.lower()}"
        if self.periods_ahead:
            text += f", sinh trước {self.periods_ahead} kỳ"
        return f"{text}, lịch động" if self.is_floating else text


def meter_number(label: str, **options: Any) -> Any:
    options = {"null": True, "blank": True} | options
    return models.DecimalField(label, max_digits=17, decimal_places=3, **options)


class MeterRuleQuerySet(RuleQuerySet["MeterRule"]):
    pass


class MeterRule(Rule):
    class Mode(models.TextChoices):
        WHEN = "when", "Khi giá trị vượt ngưỡng"
        EVERY = "every", "Mỗi khi thông số tăng thêm"

    class Compare(models.TextChoices):
        GREATER = "gt", "Lớn hơn"
        LESS = "lt", "Nhỏ hơn"

    kind = "meter"
    schedule_fields = (
        "meter",
        "active",
        "generate_open",
        "mode",
        "compare",
        "threshold",
        "frequency",
        "start_at",
        "alarm_diff",
        "end_value",
        "is_floating",
    )

    meter = models.ForeignKey(
        "meters.Meter", models.PROTECT, related_name="rules", verbose_name="thông số"
    )
    mode = models.CharField("kiểu", max_length=8, choices=Mode, default=Mode.WHEN)
    compare = models.CharField(
        "điều kiện", max_length=2, choices=Compare, default=Compare.GREATER, blank=True
    )
    threshold = meter_number("mức so sánh")
    frequency = meter_number("tần số", help_text="Cứ tăng thêm chừng này thì sinh một phiếu.")
    start_at = meter_number("bắt đầu lúc", help_text="Giá trị sinh phiếu đầu tiên.")
    alarm_diff = meter_number(
        "cảnh báo trước",
        null=False,
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Sinh phiếu sớm khi còn cách mốc chừng này.",
    )
    end_value = meter_number("kết thúc bởi", help_text="Để trống là không giới hạn.")
    is_floating = models.BooleanField(
        "lịch động",
        default=False,
        help_text="Mốc kế tiếp tính từ giá trị thông số khi làm xong phiếu trước.",
    )
    next_value = meter_number("mốc kế tiếp", editable=False)
    counted_from = meter_number("mốc kế tiếp tính từ", editable=False)

    objects = MeterRuleQuerySet.as_manager()

    class Meta(Rule.Meta):
        verbose_name = "luật thông số"
        verbose_name_plural = "luật thông số"
        constraints = [
            models.CheckConstraint(
                # Site cũ có luật tần số 0; giữ lại ở trạng thái tắt, bật lên thì phải đủ điều kiện.
                condition=Q(active=False)
                | Q(mode="when", threshold__isnull=False, compare__in=["gt", "lt"])
                | Q(
                    mode="every",
                    frequency__gt=0,
                    start_at__isnull=False,
                    alarm_diff__gte=0,
                    alarm_diff__lt=F("frequency"),
                ),
                name="meterrule_condition_complete",
                violation_error_message="Điều kiện của luật chưa đủ.",
            ),
        ]

    @property
    def target(self) -> Asset:
        asset: Asset = self.meter.asset
        return asset

    @property
    def condition(self) -> str:
        joiner = " " if self.mode == self.Mode.WHEN else ": "
        return f"{self.meter.name}{joiner}{self.public_condition}"

    @property
    def public_condition(self) -> str:
        unit = self.meter.uom
        if self.mode == self.Mode.WHEN:
            sign = str(self.Compare(self.compare).label).lower()
            return f"{sign} {format_number(self.threshold)} {unit}"
        return f"mỗi {format_number(self.frequency)} {unit}"

    def exceeded(self, value: Decimal) -> bool:
        if self.mode == self.Mode.WHEN:
            limit: Decimal | None = self.threshold
            assert limit is not None  # noqa: S101 (ràng buộc DB bảo đảm)
            return value > limit if self.compare == self.Compare.GREATER else value < limit
        due: Decimal | None = self.next_value
        if due is None or (self.end_value is not None and due > self.end_value):
            return False
        early: Decimal = due - self.alarm_diff
        return value >= early


class EventRuleQuerySet(RuleQuerySet["EventRule"]):
    pass


class EventRule(Rule):
    kind = "event"
    schedule_fields = ("asset", "event_type", "active", "generate_open")

    asset = models.ForeignKey(
        "assets.Asset", models.PROTECT, related_name="+", verbose_name="tài sản"
    )
    event_type = models.ForeignKey(
        "catalogs.EventType", models.PROTECT, related_name="+", verbose_name="loại sự kiện"
    )

    objects = EventRuleQuerySet.as_manager()

    class Meta(Rule.Meta):
        verbose_name = "luật sự kiện"
        verbose_name_plural = "luật sự kiện"

    @property
    def target(self) -> Asset:
        return self.asset

    @property
    def condition(self) -> str:
        return f"Khi ghi nhận “{self.event_type}”"


class RulePartQuerySet(models.QuerySet["RulePart"]):
    def visible_to(self, user: Any) -> Any:
        """Thấy luật thì thấy vật tư của nó."""
        condition = Q()
        for name, model in (
            ("time_rule", TimeRule),
            ("meter_rule", MeterRule),
            ("event_rule", EventRule),
        ):
            rules: Any = model.objects
            condition |= Q(**{f"{name}__in": rules.visible_to(user).order_by().values("pk")})
        return self.filter(condition)


def rule_key(model: type[Rule]) -> Any:
    return models.ForeignKey(
        model, models.CASCADE, null=True, editable=False, related_name="parts", verbose_name="luật"
    )


class RulePart(PartLine):
    """Vật tư riêng của một luật. Có dòng nào thì phiếu dùng các dòng này thay cho của kế hoạch."""

    time_rule = rule_key(TimeRule)
    meter_rule = rule_key(MeterRule)
    event_rule = rule_key(EventRule)

    objects = RulePartQuerySet.as_manager()

    class Meta(PartLine.Meta):
        verbose_name = "vật tư của luật"
        verbose_name_plural = "vật tư của luật"
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    time_rule__isnull=False, meter_rule__isnull=True, event_rule__isnull=True
                )
                | Q(time_rule__isnull=True, meter_rule__isnull=False, event_rule__isnull=True)
                | Q(time_rule__isnull=True, meter_rule__isnull=True, event_rule__isnull=False),
                name="rulepart_one_rule",
            )
        ]
