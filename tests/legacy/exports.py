"""Thư mục xuất nhỏ, cùng dạng với `scripts/legacy_export`: cột nào không nêu thì trống như
OpenERP."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from scripts.legacy_export.tables import TABLES

WRITTEN = "2025-03-01 02:00:00"
CREATED = "2024-05-06 07:08:09"
LISTS = ("_ids", "asset_document", "notification", "groups_id")
Rows = dict[str, list[dict[str, Any]]]


def row(model: str, pk: int, /, **values: Any) -> dict[str, Any]:
    columns = TABLES[model]
    if unknown := values.keys() - set(columns):
        raise KeyError(f"{model} không xuất cột {unknown}")
    empty: dict[str, Any] = {name: [] if name.endswith(LISTS) else False for name in columns}
    return empty | {"id": pk, "__last_update": WRITTEN} | values


def ref(pk: int, name: str = "x") -> list[Any]:
    return [pk, name]


def basic() -> Rows:
    """Một nhà máy nhỏ, đủ mọi loại bản ghi, không có chỗ bẩn."""
    rows: Rows = {model: [] for model in TABLES}

    def add(model: str, pk: int, **values: Any) -> None:
        rows[model].append(row(model, pk, **values))

    for pk in (4, 1, 15, 8, 6, 9, 7, 11, 13, 14, 2, 16):
        add("cmms.work.order.status", pk, name=f"Tình trạng {pk}")
    for pk in range(1, 5):
        add("cmms.maintenance.type", pk, name=f"Loại {pk}")
    add("cmms.priority", 3, name="Cao rất riêng", value=3)
    add("cmms.error.type", 2, name="Phần cơ", code="CO")
    add("cmms.event.type", 5, name="Hỏng đột ngột cũ", code="H")
    add("product.uom", 7, name="Giờ máy", active=True)
    add("res.partner", 30, name="Hãng bơm", ref="HB", active=True)
    add("res.partner", 31, name="Trần Văn An", active=True)
    add("cmms.general.setting", 1, name="Chung", unit_of_time="hours")
    add("res.users", 40, login="an.tv", name="Trần Văn An", email="an@example.com", active=True,
        partner_id=ref(31), groups_id=[47, 66, 131])  # fmt: skip
    add("hr.job", 8, name="Thợ cơ")
    add("hr.department", 9, name="Cơ điện", manager_id=ref(50))
    add("hr.department", 10, name="Tổ cơ", parent_id=ref(9))
    add("hr.employee", 50, name="Trần Văn An", code="NV1", user_id=ref(40), job_id=ref(8),
        department_id=ref(9), active=True)  # fmt: skip
    add("hr.employee", 51, name="Lê Bình", parent_id=ref(50), active=True)
    for pk in (1, 2, 3):
        add("cmms.asset.category", pk, name=f"Gốc {pk}", sys_code=pk)
    add("cmms.asset.category", 60, name="Bơm", parent_id=ref(2), sys_code=2)
    add("cmms.asset", 100, name="Nhà máy", code="NM", categ_id=ref(1))
    add("cmms.asset", 101, name="Bơm 1", code="B1", parent_id=ref(100), categ_id=ref(60),
        manufacturer_id=ref(30), bom_ids=[70], owner_employees_ids=[50],
        purchase_date="2020-01-02", is_location_part="located_at")  # fmt: skip
    add("cmms.sites", 1, name="No Site")
    add("cmms.sites", 5, name="Phú Mỹ", root=ref(100), user_ids=[40])
    add("cmms.project", 6, name="Đại tu 2025", site="Phú Mỹ", start_date="2025-01-01")
    add("product.product", 80, name="Vòng bi", default_code="VB", standard_price=12.5,
        uom_id=ref(7), active=True)  # fmt: skip
    add("cmms.bom", 70, name="Bộ bơm")
    add("cmms.bom.part.line", 71, bom_id=ref(70), product_id=ref(80), suggest_quantity=2)
    add("cmms.task", 85, name="Tra mỡ", estimate_hours=0.5)
    add("cmms.task.group", 86, name="Nhóm mỡ", task_ids=[85])
    add("cmms.meter.reading", 90, asset_id=ref(101), description="Giờ chạy", unit_id=ref(7),
        last_reading=120.0, date_submitted=CREATED)  # fmt: skip
    add("cmms.meter.reading.history", 91, meter_reading_id=ref(90), date_read=CREATED,
        value=120.0, subtracted_value=20.0, create_uid=ref(40))  # fmt: skip
    add("cmms.scheduled.maintenance", 110, name="Bảo dưỡng bơm", code="KH1",
        main_asset_id=ref(101), is_activated=True, task_ids=[85], create_date=CREATED,
        create_uid=ref(40))  # fmt: skip
    add("cmms.schedule.trigger", 111, name="Hàng tháng", schedule_id=ref(110), is_activated=True,
        start_on="2025-01-01 01:00:00", frequency=1, interval_type="months",
        no_end_date=True, nextcall="2025-03-01 01:00:00", estimate_completion_days=-1)  # fmt: skip
    add("cmms.schedule.meter.reading", 112, name="Mỗi 100 giờ", schedule_id=ref(110),
        asset_id=ref(101), type_every=True, every_unit_id=ref(7), frequency=100.0, start_at=100.0,
        nextcall=200.0, no_end_reading=True, is_activated_for_meter=True)  # fmt: skip
    add("cmms.schedule.event", 113, name="Khi hỏng", schedule_id=ref(110), asset_id=ref(101),
        event_type=ref(5), is_activated_for_event=True)  # fmt: skip
    add("cmms.trigger.day.part.line", 1, trigger_id=ref(111), product_id=ref(80),
        suggest_quantity=1)  # fmt: skip
    add("cmms.trigger.meter.part.line", 1, trigger_id=ref(112), product_id=ref(80),
        suggest_quantity=1)  # fmt: skip
    add("cmms.unusual.breakdown", 120, name="Bơm rung", code="YC1", main_asset_id=ref(101),
        state="new", arising_date=CREATED, person_detect=ref(50),
        error_type_id=ref(2), create_date=CREATED)  # fmt: skip
    order(rows, 200, "WO2605151", unusualy_breakdown_id=ref(120), work_order_status=ref(9))
    order(rows, 201, "WO2505150", schedule_id=ref(110), schedule_trigger_id=ref(111),
          sugested_start_date="2025-02-01 01:00:00", work_order_status=ref(7))  # fmt: skip
    add("cmms.wo.part.line", 210, work_order_id=ref(200), product_id=ref(80), price=10.0,
        actual_quantity=3.0, suggest_quantity=1.0)  # fmt: skip
    add("cmms.work.order.misc.cost", 211, work_order_id=ref(200), name="Thuê cẩu",
        actual_quantity=1.0, actual_price=500.0)  # fmt: skip
    message(rows, 300, "comment", "<p>Đã xem &amp; ghi nhận</p>")
    message(rows, 301, "notification",
            "<div>&nbsp; &bull; <b>Tình trạng</b>: Mới &rarr; Mở</div>"
            "<div>&nbsp; &bull; <b>Tài Sản</b>: A &rarr; B</div>")  # fmt: skip
    add("mail.followers", 310, res_model="cmms.work.order", res_id=200, partner_id=ref(31))
    return rows


def order(rows: Rows, pk: int, code: str | bool, **values: Any) -> dict[str, Any]:
    fields = {
        "name": f"Phiếu {pk}", "code": code, "main_asset_id": ref(101),
        "work_order_status": ref(1), "create_date": CREATED, "create_uid": ref(40),
    }  # fmt: skip
    found = row("cmms.work.order", pk, **fields | values)
    rows["cmms.work.order"].append(found)
    return found


def message(rows: Rows, pk: int, kind: str, body: str, **values: Any) -> None:
    fields = {"model": "cmms.work.order", "res_id": 200, "author_id": ref(31), "date": CREATED}
    rows["mail.message"].append(row("mail.message", pk, type=kind, body=body, **fields | values))


def write(folder: Path, rows: Rows, files: Iterable[tuple[str, int, bytes]] = ()) -> Path:
    files = list(files)
    folder.mkdir(parents=True, exist_ok=True)
    tables = {}
    for model, items in rows.items():
        lines = [json.dumps(item, ensure_ascii=False) + "\n" for item in items]
        (folder / f"{model}.jsonl").write_text("".join(lines), encoding="utf-8")
        tables[model] = {"count": len(items)}
    for column, pk, data in files:
        path = folder / "files" / column / str(pk)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    stamps = {"started_at": "2026-12-25T01:00:00+00:00", "finished_at": "2026-12-25T02:00:00+00:00"}
    counts = {model: len(items) for model, items in rows.items()}
    stored = Counter(column for column, _, _ in files)
    manifest = {
        "trial": False,
        "tables": tables,
        "counts_before": counts,
        "files": {column: {"count": count} for column, count in stored.items()},
    } | stamps
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return folder
