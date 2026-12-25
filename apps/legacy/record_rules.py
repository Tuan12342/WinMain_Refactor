"""Cột phải tính của yêu cầu, nhân viên, tài sản, Site và các bảng nhỏ."""

from __future__ import annotations

from typing import Any

from apps.accounts.models import Employee
from apps.assets.models import AssetCategory, Site
from apps.repair_requests.states import State

from .columns import moment
from .context import Context, Note
from .order_rules import OrderRules
from .plan_rules import MeterRuleRules, TimeRuleRules
from .rule_base import Rules, once, text
from .source import Row, link_id
from .tables import BY_NAME
from .trees import place_assets

DISABLED = {"0", "false", "no", "n", "không", "khong", "không cho phép"}
ENABLED = {"", "1", "true", "yes", "y", "có", "co", "cho phép", "ok", "x"}


class RequestRules(Rules):
    legacy = "cmms.unusual.breakdown"

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        values["downtime_to"] = self.end_after(
            row, "downtime_from", "downtime_to", "Ngày kết thúc dừng máy"
        )
        if values["state"] not in State.values:
            raise ValueError(f"Yêu cầu {row['id']} có tình trạng lạ: {values['state']!r}")


class DowntimeRules(Rules):
    """Hai ngày đều bắt buộc ở web mới; giá trị gốc không dùng được thì ghi vào nhật ký phiếu."""

    legacy = "cmms.downtime.history"

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        first, last = moment(row["downtime_from"]), moment(row["downtime_to"])
        start = first or last or self.context.audit(row)[0] or self.context.source.exported_at
        values["downtime_from"], values["downtime_to"] = start, last or start
        if first is None or last is None:
            self.issue("Thiếu ngày bắt buộc", row, "downtime_to", "Lấy ngày còn lại")
        elif last < first:
            values["downtime_to"] = start
            self.issue("Kết thúc trước bắt đầu", row, "downtime_to", "Lấy ngày bắt đầu")
            order = link_id(row["wo_id"]) or 0
            label = "Kết thúc trong lịch sử dừng máy"
            self.context.notes.append(Note("cmms.work.order", order, label, last))


class EmployeeRules(Rules):
    legacy = "hr.employee"

    def __init__(self, context: Context) -> None:
        super().__init__(context)
        native = Employee.objects.filter(legacy_id=None, user__isnull=False)
        self.users = set(native.values_list("user_id", flat=True))

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        user = self.context.new_id("res.users", link_id(row["user_id"]))
        if user is not None and not once(self.users, user):
            self.issue("Tài khoản gắn nhiều nhân viên", row, "user_id", "Giữ ở nhân viên đầu")
            user = None
        values["user_id"] = user


class AssetRules(Rules):
    legacy = "cmms.asset"

    def __init__(self, context: Context) -> None:
        super().__init__(context)
        self.places = place_assets(context)
        self.classes = dict(AssetCategory.objects.values_list("pk", "sys_code"))

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        place = self.places[row["id"]]
        values |= {
            "name": place.name,
            "full_name": place.full_name,
            "path": place.path,
            "depth": place.depth,
            "numchild": len(place.children),
            "asset_class": self.classes[values["category_id"]],
        }
        # Site cũ có hai ô cùng nhãn "Model".
        first, second = text(row["asset_model"]), text(row["model"])
        table = BY_NAME[self.legacy]
        model = self.context.fit(table, row, "model_name", first or second, "asset_model")
        values["model_name"] = model
        if first and second and first != second:
            self.issue("Hai ô Model khác nhau", row, "model", f"Giữ “{first}”")


class SiteRules(Rules):
    legacy = "cmms.sites"

    def __init__(self, context: Context) -> None:
        super().__init__(context)
        native = Site.objects.filter(legacy_id=None)
        self.names = set(native.values_list("name", flat=True))

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        raw = self.context.fit(BY_NAME[self.legacy], row, "name", text(row["name"]), "name")
        name, number = raw, 1
        while not once(self.names, name):
            number += 1
            name = f"{raw} ({number})"
        if number > 1:
            self.issue("Tên Site trùng", row, "name", f"Đổi thành “{name}”")
        values["name"] = name


class ProjectRules(Rules):
    """Dự án ở site cũ ghi Site bằng chữ, không phải khoá ngoại."""

    legacy = "cmms.project"

    def __init__(self, context: Context) -> None:
        super().__init__(context)
        sites = context.source.rows("cmms.sites").items()
        names = [text(row["name"]).casefold() for _, row in sites]
        # Hai Site cùng tên thì không biết dự án thuộc Site nào.
        self.by_name = {
            name: pk for name, (pk, _) in zip(names, sites, strict=True) if names.count(name) == 1
        }
        self.system = Site.objects.get(is_system=True).pk

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        name = text(row["site"])
        old = int(name) if name.isdecimal() else self.by_name.get(name.casefold())
        found = self.context.new_id("cmms.sites", old)
        if found is None:
            self.issue(
                "Ô Site của dự án không phải tên Site", row, "site", "Thành dự án dùng chung"
            )
        values["site_id"] = found or self.system


class MoveRules(Rules):
    legacy = "cmms.change.location.history"

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        values["from_name"] = row["from_asset"][1] if row["from_asset"] else ""
        values["to_name"] = row["to_asset"][1] if row["to_asset"] else ""
        values["moved_at"] = moment(row["change_location_date"]) or self.context.audit(row)[0]


class MeterRules(Rules):
    legacy = "cmms.meter.reading"

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        """“Cho phép” của site cũ là ô chữ tự do."""
        if not row["date_submitted"]:
            # Số của OpenERP không có giá trị trống: chưa đọc lần nào cũng trả 0.
            values |= {"last_value": None, "previous_value": None, "difference": None}
        allowed = text(row["value_enable"]).casefold()
        values["enabled"] = allowed not in DISABLED
        if allowed not in DISABLED | ENABLED:
            self.issue("Ô “Cho phép” có chữ lạ", row, "value_enable", "Coi là cho phép")


RULES: dict[str, type[Rules]] = {
    rules.legacy: rules
    for rules in (
        OrderRules, RequestRules, EmployeeRules, AssetRules, SiteRules, ProjectRules, MoveRules,
        DowntimeRules, MeterRules, MeterRuleRules, TimeRuleRules,
    )
}  # fmt: skip


def rules_for(context: Context, legacy: str) -> Rules | None:
    found = RULES.get(legacy)
    return found(context) if found else None
