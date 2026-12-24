"""Form của ba loại luật. Khối "Dùng riêng cho luật này" để trống thì lấy của kế hoạch."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from django.db.models import Manager

from apps.assets.fields import ScopedModelChoiceField
from apps.assets.models import Asset
from apps.core.chatter.services import as_text
from apps.core.forms import moment_input, trim_decimals
from apps.core.lists.lookups import LookupSelect
from apps.meters.models import Meter
from apps.workorders.services import check_project

from .form_base import CONTENT, CONTENT_WIDGETS, ContentForm
from .models import EventRule, MaintenancePlan, MeterRule, TimeRule
from .rule_models import Rule
from .schedule import nth_due

COMMON = ("name", "active", "generate_open")
MODE_FIELDS = {
    MeterRule.Mode.WHEN: ("compare", "threshold"),
    MeterRule.Mode.EVERY: ("frequency", "start_at", "alarm_diff", "end_value", "is_floating"),
}
MAX_HINT = 80
YEARS = range(2000, 2101)
LONGEST = timedelta(days=365 * 20 + 5)


class RuleForm(ContentForm):
    when_fields: tuple[str, ...] = ()
    """Các ô nói khi nào sinh phiếu."""

    def __init__(self, *args: Any, plan: MaintenancePlan, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.plan = plan
        self.instance.plan = plan
        for name in CONTENT:
            self.fields[name].help_text = inherited(plan, name)

    def asset_of(self, data: dict[str, Any]) -> Asset | None:
        return data.get("asset")

    def clean(self) -> dict[str, Any]:
        data = super().clean()
        asset, project = self.asset_of(data), data.get("project")
        # `BaseWorkOrderForm` chỉ kiểm khi hai ô vừa đổi; ở đây tài sản có thể là của kế hoạch.
        if asset and project and "project" in self.changed_data:
            check_project(project, asset)
        return data


def inherited(plan: MaintenancePlan, name: str) -> str:
    """Giá trị phiếu sẽ có nếu ô này để trống."""
    if isinstance(getattr(plan, name), Manager):
        count = getattr(plan, name).count()
        value = f"{count} mục" if count else ""
    else:
        value = as_text(plan, name)
    if len(value) > MAX_HINT:
        value = f"{value[:MAX_HINT].rstrip()}…"
    return f"Để trống: theo kế hoạch ({value})." if value else "Kế hoạch cũng đang để trống."


class TimeRuleForm(RuleForm):
    when_fields = (
        "anchor_at",
        "frequency",
        "unit",
        "periods_ahead",
        "end_at",
        "asset",
        "is_floating",
    )
    asset = ScopedModelChoiceField(
        Asset.objects.all(),
        label="Tài sản",
        required=False,
        widget=LookupSelect("assets"),
        help_text="Để trống thì lấy tài sản của kế hoạch.",
    )

    class Meta:
        model = TimeRule
        fields = (
            *COMMON,
            "anchor_at",
            "frequency",
            "unit",
            "periods_ahead",
            "end_at",
            "asset",
            "is_floating",
            *CONTENT,
        )
        widgets = CONTENT_WIDGETS | {"anchor_at": moment_input(), "end_at": moment_input()}

    def asset_of(self, data: dict[str, Any]) -> Asset | None:
        return data.get("asset") or self.plan.asset

    def clean(self) -> dict[str, Any]:
        data = super().clean()
        anchor, end = data.get("anchor_at"), data.get("end_at")
        if anchor and end and end < anchor:
            self.add_error("end_at", "Ngày hết hạn phải sau ngày bắt đầu.")
        if anchor and anchor.year not in YEARS:
            self.add_error("anchor_at", f"Năm phải từ {YEARS[0]} tới {YEARS[-1]}.")
        elif anchor and {"frequency", "unit", "periods_ahead"} <= data.keys():
            self.check_span(anchor, data)
        return data

    def check_span(self, anchor: datetime, data: dict[str, Any]) -> None:
        """Chọn nhầm đơn vị ("365 Năm") thì phép tính kỳ có thể ra ngoài lịch."""
        periods = data["periods_ahead"] + 1
        try:
            far = nth_due(anchor, data["frequency"], data["unit"], periods)
        except (OverflowError, ValueError):
            far = None
        if far is None or far - anchor > LONGEST:
            text = f"Một kỳ cộng số kỳ sinh trước dài quá {LONGEST.days // 365} năm."
            self.add_error("frequency", text)


class MeterRuleForm(RuleForm):
    when_fields = ("meter", "mode", *(name for names in MODE_FIELDS.values() for name in names))
    asset = None  # type: ignore[assignment]  # tài sản là của thông số
    meter = ScopedModelChoiceField(
        Meter.objects.select_related("asset"), label="Thông số", widget=LookupSelect("meters")
    )

    class Meta:
        model = MeterRule
        fields = (
            *COMMON,
            "meter",
            "mode",
            "compare",
            "threshold",
            "frequency",
            "start_at",
            "alarm_diff",
            "end_value",
            "is_floating",
            *CONTENT,
        )
        widgets = CONTENT_WIDGETS

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["alarm_diff"].required = False
        trim_decimals(self, "threshold", "frequency", "start_at", "alarm_diff", "end_value")
        for mode, names in MODE_FIELDS.items():
            for name in names:
                self.fields[name].widget.attrs["data-mode"] = mode.value

    def asset_of(self, data: dict[str, Any]) -> Asset | None:
        meter = data.get("meter")
        return meter.asset if meter else None

    def clean(self) -> dict[str, Any]:
        data = super().clean()
        mode = data.get("mode")
        if mode not in MODE_FIELDS:
            return data
        # Ô của kiểu kia bị ẩn trên trang; xoá đi để không để lại số không ai thấy.
        other = MeterRule.Mode.EVERY if mode == MeterRule.Mode.WHEN else MeterRule.Mode.WHEN
        blank = {"compare": "", "alarm_diff": 0, "is_floating": False}
        for name in MODE_FIELDS[other]:
            self.errors.pop(name, None)
            data[name] = blank.get(name)
        if mode == MeterRule.Mode.WHEN:
            self.need(data, "threshold", "Nhập mức so sánh.")
            self.need(data, "compare", "Chọn lớn hơn hoặc nhỏ hơn.")
            return data
        data["alarm_diff"] = data.get("alarm_diff") or 0
        self.need(data, "start_at", "Nhập giá trị sinh phiếu đầu tiên.")
        frequency = data.get("frequency")
        if "frequency" not in self.errors and (frequency is None or frequency <= 0):
            self.add_error("frequency", "Tần số phải lớn hơn 0.")
        elif frequency and data["alarm_diff"] >= frequency:
            self.add_error("alarm_diff", "Cảnh báo trước phải nhỏ hơn tần số.")
        return data

    def need(self, data: dict[str, Any], name: str, message: str) -> None:
        if name not in self.errors and data.get(name) in (None, ""):
            self.add_error(name, message)


class EventRuleForm(RuleForm):
    when_fields = ("event_type", "asset")

    class Meta:
        model = EventRule
        fields = (*COMMON, "event_type", "asset", *CONTENT)
        widgets = CONTENT_WIDGETS


RULE_FORMS: dict[str, tuple[type[Rule], type[RuleForm]]] = {
    "time": (TimeRule, TimeRuleForm),
    "meter": (MeterRule, MeterRuleForm),
    "event": (EventRule, EventRuleForm),
}
