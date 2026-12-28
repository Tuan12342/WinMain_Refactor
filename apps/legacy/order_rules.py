"""Cột phải tính của phiếu công việc."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from apps.workorders.statuses import FINISHED

from .context import UNREADABLE, Context
from .plan_rules import match_rules
from .rule_base import Rules, once, text
from .source import Row, link_id


class OrderRules(Rules):
    legacy = "cmms.work.order"

    def __init__(self, context: Context) -> None:
        super().__init__(context)
        orders = context.source.rows(self.legacy).values()
        self.raw_codes = {text(row["code"]) for row in orders}
        self.codes: set[str] = set()
        self.periods: set[tuple[int, Any]] = set()
        self.requests: set[int] = set()
        self.request_of = self.by_order("cmms.unusual.breakdown", "wo_id")
        self.event_of = self.by_order("cmms.asset.event", "work_order_id")
        self.meters = match_rules(context.source)

    def by_order(self, model: str, column: str) -> dict[int | None, int]:
        rows = self.context.source.rows(model).items()
        return {link_id(row[column]): pk for pk, row in rows if row[column]}

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        values["code"] = self.code(row)
        raw = Decimal(str(row["progress_rate"] or 0))
        values["progress"] = round(min(max(raw, Decimal(0)), Decimal(100)), 2)
        if not 0 <= raw <= 100:
            self.issue("Tiến độ ngoài 0–100", row, "progress_rate", "Đưa về giới hạn")
        values["is_backlog"] = link_id(row["work_order_status"]) not in FINISHED
        values["repair_request_id"] = self.request(row)
        values["actual_end"] = self.end_after(
            row, "date_start", "date_completed", "Ngày kết thúc thực tế"
        )
        values["downtime_to"] = self.end_after(
            row, "downtime_from", "downtime_to", "Ngày kết thúc dừng máy"
        )
        values["time_rule_id"], values["scheduled_for"] = self.period(row, values["planned_start"])
        match = self.meters.get(link_id(row["schedule_meter_reading_trigger"]) or 0)
        values["source_meter_id"] = self.context.new_id(
            "cmms.meter.reading", match.meter if match else None
        )
        event = self.event_of.get(row["id"]) if values["event_rule_id"] else None
        values["source_event_id"] = self.context.new_id("cmms.asset.event", event)

    def code(self, row: Row) -> str:
        raw = text(row["code"])
        base = code = raw or f"LEGACY-{row['id']}"
        number = 1
        while code in self.codes or (number > 1 and code in self.raw_codes):
            number += 1
            code = f"{base}-{number}"
        self.codes.add(code)
        if code != raw:
            kind = "Mã phiếu trùng" if raw else "Mã phiếu trống"
            self.issue(kind, row, "code", f"Đổi thành {code}")
        return code

    def request(self, row: Row) -> int | None:
        old = link_id(row["unusualy_breakdown_id"]) or self.request_of.get(row["id"])
        if old is None:
            return None
        found = self.context.new_id("cmms.unusual.breakdown", old)
        if found is None:
            self.issue(UNREADABLE, row, "unusualy_breakdown_id", "Để trống")
        elif not once(self.requests, found):
            self.issue("Yêu cầu có nhiều phiếu", row, "unusualy_breakdown_id", "Giữ ở phiếu đầu")
            return None
        return found

    def period(self, row: Row, due: Any) -> tuple[int | None, Any]:
        """Luật thời gian và kỳ của phiếu; mỗi kỳ của một luật chỉ được một phiếu."""
        old = link_id(row["schedule_trigger_id"])
        if old is None:
            return None, None
        rule = self.context.new_id("cmms.schedule.trigger", old)
        if rule is None:
            self.issue(UNREADABLE, row, "schedule_trigger_id", "Để trống")
            return None, None
        if due is not None and not once(self.periods, (rule, due)):
            kind = "Hai phiếu cùng luật cùng hạn"
            self.issue(kind, row, "schedule_trigger_id", "Bỏ luật, giữ kế hoạch")
            return None, None
        return rule, due
