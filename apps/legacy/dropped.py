"""Cột đã xuất mà web mới không có chỗ chứa. Báo cáo đối chiếu đếm từng cột để người dùng quyết."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from .context import Context
from .files import Files
from .source import link_id

DROPPED = {
    "cmms.scheduled.maintenance": {
        "maintenance_type": "phiếu sinh ra luôn là loại Định kỳ",
        "bom_ids": "kế hoạch chỉ có vật tư từng dòng",
    },
    "cmms.meter.reading": {"notes": "thông số không có ô ghi chú"},
    "cmms.unusual.breakdown": {"phase_arising_id": "yêu cầu không có công đoạn phát sinh"},
    "cmms.task": {"document_ids": "thư viện tài liệu làm ở P2"},
    "cmms.project": {"document_ids": "thư viện tài liệu làm ở P2"},
    "cmms.task.group": {"asset_ids": "nhóm công việc không gắn tài sản"},
    "cmms.document": {"note": "file đính kèm không có ghi chú"},
    "cmms.work.order.log": {"completion_note": "không có bảng nhật ký công"},
    "mail.message": {"attachment_ids": "file vẫn nạp, gắn vào phiếu chứ không vào tin nhắn"},
    "product.uom": {"symbol": "đơn vị tính chỉ có tên"},
    "cmms.general.setting": {"sent_mail": "gửi email để tắt, quản trị tự bật"},
}
IGNORED = {
    "res.partner": {"supplier", "customer", "is_company"},
    "cmms.schedule.trigger": {"is_generated"},
    "cmms.work.order.log": {"work_order_id", "user_id", "hours_taken", "create_date"},
    "cmms.work.order.misc.cost": {"schedule_id"},
    "ir.attachment": {"type"},
    "cmms.general.setting": {"name"},
    "res.groups": {"name", "full_name"},
}
"""Không mang thông tin riêng: cờ phân loại, hoặc cột đi kèm một cột ở trên."""
USUAL_TYPE = 1
"""Loại bảo trì Định kỳ, đúng với loại mà web mới đặt."""


def dropped(context: Context) -> Iterator[tuple[str, int, str]]:
    """(bảng và cột, số bản ghi có giá trị, vì sao không nạp); chỉ cột có dữ liệu."""
    source = context.source
    for model, columns in DROPPED.items():
        for column, reason in columns.items():
            values = [row[column] for row in source.rows(model).values()]
            if column == "maintenance_type":
                values = [value for value in values if link_id(value) != USUAL_TYPE]
            if count := sum(map(has_value, values)):
                yield f"{model}.{column}", count, reason
    if loose := Files(context).unattached():
        yield "cmms.document", len(loose), "không gắn với tài sản, phiếu, yêu cầu hay kế hoạch"
    for name, found in source.manifest.get("not_exported", {}).items():
        yield name, found, "không xuất"


def has_value(value: Any) -> bool:
    return bool(value.strip() if isinstance(value, str) else value)
