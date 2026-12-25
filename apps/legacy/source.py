"""Đọc thư mục do `scripts/legacy_export` tạo ra, bỏ các bản ghi không nạp và nêu lý do."""

from __future__ import annotations

import json
from datetime import datetime
from functools import cached_property
from pathlib import Path
from typing import Any

Row = dict[str, Any]

# Bản ghi thử tạo lúc khảo sát (báo cáo brainstorm-261223-0945-legacy-site-analysis).
TEST_RECORDS: dict[str, set[int]] = {
    "hr.employee": {396},
    "cmms.asset": {145258, 145259, 145260},
    "product.product": {87511},
    "cmms.unusual.breakdown": {235},
    "cmms.work.order": {22109},
    "cmms.task": {316},
    "cmms.task.group": {62},
    "cmms.sites": {21},
    "cmms.scheduled.maintenance": {721},
    "cmms.schedule.trigger": {3013, 3014},
    "cmms.meter.reading": {916},
    "cmms.schedule.meter.reading": {742, 743},
    "cmms.schedule.event": {2},
    "cmms.downtime.history": {37},
}
TEST = "Bản ghi thử ZZTEST"
ORPHAN = "Bản ghi cha không có hoặc không đọc được"
PERSONAL = "Danh bạ của một người dùng, đã có ở bảng người dùng"

OWNERS = {
    "cmms.bom.part.line": ("bom_id", "cmms.bom"),
    "cmms.asset.part.line": ("asset_id", "cmms.asset"),
    "cmms.asset.business": ("asset_id", "cmms.asset"),
    "cmms.change.location.history": ("name", "cmms.asset"),
    "cmms.meter.reading.history": ("meter_reading_id", "cmms.meter.reading"),
    "cmms.schedule.part.line": ("schedule_id", "cmms.scheduled.maintenance"),
    "cmms.schedule.trigger": ("schedule_id", "cmms.scheduled.maintenance"),
    "cmms.schedule.meter.reading": ("schedule_id", "cmms.scheduled.maintenance"),
    "cmms.schedule.event": ("schedule_id", "cmms.scheduled.maintenance"),
    "cmms.trigger.day.part.line": ("trigger_id", "cmms.schedule.trigger"),
    "cmms.trigger.meter.part.line": ("trigger_id", "cmms.schedule.meter.reading"),
    "cmms.trigger.event.part.line": ("trigger_id", "cmms.schedule.event"),
    "cmms.asset.event": ("asset_id", "cmms.asset"),
    "cmms.wor.part.line": ("work_request_id", "cmms.unusual.breakdown"),
    "cmms.task.line": ("work_order_id", "cmms.work.order"),
    "cmms.wo.part.line": ("work_order_id", "cmms.work.order"),
    "cmms.work.order.misc.cost": ("work_order_id", "cmms.work.order"),
    "cmms.downtime.history": ("wo_id", "cmms.work.order"),
}
"""Dòng con: không có bản ghi cha thì web mới không có chỗ chứa."""
REPEATED = "Phiếu có nhiều dòng dừng máy, chỉ giữ dòng mới nhất"
PARTNER_COLUMNS = (
    ("cmms.asset", ("manufacturer_id", "supplier", "partner_id")),
    ("cmms.work.order", ("supplier",)),
    ("cmms.asset.business", ("name",)),
)


def link_id(value: Any) -> int | None:
    """many2one là `[id, tên]`, trống là `False`."""
    if isinstance(value, (list, tuple)):
        return int(value[0]) if value else None
    return int(value) if value else None


class Source:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        self._kept: dict[str, dict[int, Row]] = {}
        self.skipped: dict[str, dict[int, str]] = {}

    def raw(self, model: str) -> list[Row]:
        with (self.folder / f"{model}.jsonl").open(encoding="utf-8") as file:
            return [json.loads(line) for line in file]

    def rows(self, model: str) -> dict[int, Row]:
        """Bản ghi sẽ nạp, theo thứ tự id."""
        if model not in self._kept:
            kept, skipped = {}, {}
            for row in self.raw(model):
                reason = self._skip_reason(model, row)
                if reason:
                    skipped[row["id"]] = reason
                else:
                    kept[row["id"]] = row
            self._kept[model], self.skipped[model] = dict(sorted(kept.items())), skipped
        return self._kept[model]

    def _skip_reason(self, model: str, row: Row) -> str:
        if row["id"] in TEST_RECORDS.get(model, ()):
            return TEST
        if model == "cmms.downtime.history" and row["id"] not in self._last_downtimes:
            return REPEATED
        if model in OWNERS:
            column, owner = OWNERS[model]
            return self._owner_reason(owner, link_id(row[column]))
        if model == "mail.message":
            return self._owner_reason(row["model"], row["res_id"])
        if model == "mail.followers":
            return self._owner_reason(row["res_model"], row["res_id"])
        if model == "res.partner" and row["id"] in self._personal_partners:
            return PERSONAL
        return ""

    def _owner_reason(self, model: str, pk: int | None) -> str:
        if pk in TEST_RECORDS.get(model, ()):
            return TEST
        if pk in self.rows(model):
            return ""
        return TEST if self.skipped[model].get(pk or 0) == TEST else ORPHAN

    @property
    def exported_at(self) -> datetime:
        """Dùng khi site cũ không có ngày nào cho bản ghi."""
        return datetime.fromisoformat(self.manifest["started_at"])

    @cached_property
    def user_of_partner(self) -> dict[int, int]:
        users = self.rows("res.users").items()
        return {partner: pk for pk, row in users if (partner := link_id(row["partner_id"]))}

    @cached_property
    def _last_downtimes(self) -> set[int]:
        rows = sorted(self.raw("cmms.downtime.history"), key=lambda row: int(row["id"]))
        return set({link_id(row["wo_id"]): int(row["id"]) for row in rows}.values())

    @cached_property
    def _personal_partners(self) -> set[int]:
        used = {
            link_id(row[column])
            for model, columns in PARTNER_COLUMNS
            for row in self.rows(model).values()
            for column in columns
        }
        return self.user_of_partner.keys() - used

    def file(self, model: str, column: str, pk: int) -> Path | None:
        path = self.folder / "files" / f"{model}.{column}" / str(pk)
        return path if path.exists() else None
