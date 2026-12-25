"""Cột phải tính của luật sinh phiếu, và việc dò thông số cho luật thông số (KB-04)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from apps.meters.models import Meter
from apps.planning.models import MeterRule
from apps.planning.schedule import Interval, nth_due

from .columns import Number, moment
from .context import UNKNOWN, Context
from .rule_base import Rules
from .source import Row, Source, link_id

MAX_AHEAD = 60
"""Giới hạn của `TimeRule.periods_ahead`."""


@dataclass(frozen=True)
class Match:
    meter: int | None
    """id cũ của thông số; trống là không xác định được."""
    problem: str = ""


def is_when(row: Row) -> bool:
    """Luật đánh dấu cả hai kiểu, hoặc không kiểu nào, thì coi là kiểu vượt ngưỡng."""
    return bool(row["type_when"] or not row["type_every"])


def uom_of(row: Row) -> int | None:
    when, every = link_id(row["when_unit_id"]), link_id(row["every_unit_id"])
    return (when or every) if is_when(row) else (every or when)


def plain(text: Any) -> str:
    return " ".join(str(text or "").casefold().split())


def match_rules(source: Source) -> dict[int, Match]:
    """Dò theo (tài sản, ĐVT); còn nhiều thì lấy thông số có tên nằm trong tên luật."""
    meters = defaultdict(list)
    for pk, row in source.rows("cmms.meter.reading").items():
        place = link_id(row["asset_id"]), link_id(row["unit_id"])
        meters[place].append((pk, plain(row["description"])))
    return {
        pk: choose(meters[link_id(row["asset_id"]), uom_of(row)], plain(row["name"]))
        for pk, row in source.rows("cmms.schedule.meter.reading").items()
    }


def choose(candidates: list[tuple[int, str]], rule_name: str) -> Match:
    if len(candidates) == 1:
        return Match(candidates[0][0])
    if not candidates:
        return Match(None, "Tài sản không có thông số cùng đơn vị tính")
    named = [(len(name), pk) for pk, name in candidates if name and name in rule_name]
    longest = [pk for size, pk in named if size == max(named)[0]]
    if len(longest) == 1:
        return Match(longest[0])
    return Match(None, f"Có {len(candidates)} thông số cùng đơn vị tính, tên không chỉ rõ cái nào")


def unknown_meter(context: Context, row: Row) -> int:
    """Luật phải trỏ tới một thông số. Không rõ thì tạo thông số đang tắt để giữ chỗ."""
    asset = context.new_id("cmms.asset", link_id(row["asset_id"])) or context.unknown_place
    uom = context.new_id("product.uom", uom_of(row)) or context.unknown("product.uom")
    same = Meter.objects.filter(legacy_id=None, asset=asset, uom=uom, name=UNKNOWN).first()
    if same is None:
        same = Meter.objects.create(asset_id=asset, uom_id=uom, name=UNKNOWN, enabled=False)
    return same.pk


class MeterRuleRules(Rules):
    legacy = "cmms.schedule.meter.reading"

    def __init__(self, context: Context) -> None:
        super().__init__(context)
        self.matches = match_rules(context.source)

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        when, match = is_when(row), self.matches[row["id"]]
        values["mode"] = MeterRule.Mode.WHEN if when else MeterRule.Mode.EVERY
        meter = self.context.new_id("cmms.meter.reading", match.meter)
        values["meter_id"] = meter or unknown_meter(self.context, row)
        problem = match.problem or incomplete(values, when)
        if bool(row["type_when"]) == bool(row["type_every"]):
            kind = "Kiểu luật thông số không rõ"
            self.issue(kind, row, "type_when", "Coi là kiểu vượt ngưỡng")
        values["active"] = bool(row["is_activated_for_meter"]) and not problem
        if problem:
            self.issue("Luật thông số phải tắt", row, "name", problem)
        limit = number(row["end_by"])
        values["end_value"] = limit if limit > 0 and not row["no_end_reading"] else None
        values["next_value"] = values["counted_from"] = None
        frequency = values["frequency"] or 0
        if when or frequency <= 0:
            return
        start = values["start_at"] or 0
        values["next_value"] = due = max(number(row["nextcall"]), start)
        if due > start:
            # Đã sinh phiếu cho mốc trước đó.
            values["counted_from"] = due - frequency


def number(value: Any) -> Any:
    return Number("", 3, 0).read(value)


def incomplete(values: dict[str, Any], when: bool) -> str:
    """Vì sao luật không chạy được, trống là chạy được."""
    if when:
        return "" if values["threshold"] else "Mức so sánh trống hoặc bằng 0"
    frequency = values["frequency"] or 0
    if frequency <= 0:
        return "Tần số bằng 0"
    if not 0 <= values["alarm_diff"] < frequency:
        return "Cảnh báo trước không nhỏ hơn tần số"
    return "" if values["start_at"] is not None else "Không có giá trị bắt đầu"


class TimeRuleRules(Rules):
    legacy = "cmms.schedule.trigger"

    def __call__(self, row: Row, values: dict[str, Any]) -> None:
        frequency = int(row["frequency"] or 0)
        values["active"] = bool(row["is_activated"]) and frequency >= 1
        values["frequency"] = max(frequency, 1)
        if frequency < 1:
            self.issue("Luật thời gian phải tắt", row, "frequency", "Đặt tần suất 1 và tắt luật")
        if row["interval_type"] not in Interval.values:
            values["active"] = False
            self.issue("Luật thời gian phải tắt", row, "interval_type", "Đặt đơn vị ngày và tắt")
            unit = Interval.DAYS
        else:
            unit = Interval(row["interval_type"])
        values["unit"] = unit
        ahead = int(row["duration_generate"] or 0)
        values["periods_ahead"] = min(max(ahead, 0), MAX_AHEAD)
        if values["periods_ahead"] != ahead:
            self.issue(
                "Số kỳ sinh trước ngoài giới hạn", row, "duration_generate", "Đưa về giới hạn"
            )
        end = values["end_at"] = None if row["no_end_date"] else moment(row["end_date"])
        values["next_due"] = values["last_scheduled_for"] = None
        # Site cũ dời `nextcall` sang kỳ sau khi sinh phiếu; còn bằng ngày bắt đầu là chưa sinh.
        due = moment(row["nextcall"])
        if due is None or due <= values["anchor_at"]:
            return
        values["last_scheduled_for"] = nth_due(due, values["frequency"], unit, -1)
        if end is None or due <= end:
            values["next_due"] = due
