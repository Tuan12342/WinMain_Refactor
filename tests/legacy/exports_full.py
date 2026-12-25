"""Bản xuất có dòng ở mọi bảng được ánh xạ: `exports.basic` để trống vài bảng."""

from __future__ import annotations

from typing import Any

from .exports import CREATED, Rows, basic, ref, row


def full() -> Rows:
    rows = basic()

    def add(model: str, pk: int, **values: Any) -> None:
        rows[model].append(row(model, pk, **values))

    add("cmms.error.level", 1, name="Nặng")
    add("cmms.downtime.type", 1, name="Ngoài kế hoạch")
    add("cmms.work.order.type", 1, name="Sửa chữa")
    add("cmms.misc.cost.type", 1, name="Thuê ngoài", code="TN")
    add("cmms.phase.arising", 1, name="Vận hành")
    add("cmms.asset.status", 1, name="Đang chạy")
    add("cmms.asset.important.level", 1, name="Quan trọng")
    add("cmms.asset.location.code", 1, name="Kho A", code="KA")
    add("cmms.asset.part.line", 1, asset_id=ref(101), product_id=ref(80), suggest_quantity=4,
        commit_date="2024-01-01")  # fmt: skip
    add("cmms.asset.business", 1, asset_id=ref(101), name=ref(30), role_type="supplier",
        supp_part_number="SP-1")  # fmt: skip
    add("cmms.change.location.history", 1, name=ref(101), from_asset=ref(100, "Nhà máy"),
        description="Chuyển xưởng", change_location_date="2024-03-01 00:00:00")  # fmt: skip
    add("cmms.schedule.part.line", 1, schedule_id=ref(110), product_id=ref(80),
        suggest_quantity=3)  # fmt: skip
    add("cmms.trigger.event.part.line", 1, trigger_id=ref(113), product_id=ref(80),
        suggest_quantity=5)  # fmt: skip
    add("cmms.asset.event", 130, asset_id=ref(101), name=ref(5), date_submitted=CREATED,
        work_order_id=ref(201))  # fmt: skip
    add("cmms.wor.part.line", 1, work_request_id=ref(120), product_id=ref(80),
        suggest_quantity=2)  # fmt: skip
    add("cmms.task.line", 1, work_order_id=ref(200), name=ref(85), estimate_hours=1.5,
        actual_hours=2.0, status=True)  # fmt: skip
    add("cmms.downtime.history", 1, wo_id=ref(200), downtime_from="2025-02-01 00:00:00",
        downtime_to="2025-02-01 05:00:00", time_to_repair=5.0)  # fmt: skip
    return rows
