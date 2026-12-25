"""Khi nào không được nạp, và dọn chỗ cho các cột duy nhất trước khi nạp lại."""

from __future__ import annotations

from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.core.management.base import CommandError
from django.db.models import CharField, F, Value
from django.db.models.functions import Cast, Concat

from apps.accounts.models import Employee
from apps.assets.models import Asset, Site
from apps.core.models import Attachment, ChangeLog, Comment
from apps.meters.models import Meter, MeterReading
from apps.planning.models import MaintenancePlan
from apps.repair_requests.models import RepairRequest
from apps.workorders.models import DowntimeHistory, WorkOrder

from .context import PLACE_CODE, UNKNOWN
from .messages import IMPORT_NOTE
from .source import Source
from .tables import BY_NAME

SHOWN = 10
MAIN = {
    "cmms.asset": "tài sản",
    "cmms.meter.reading": "thông số",
    "cmms.meter.reading.history": "lần đọc thông số",
    "cmms.scheduled.maintenance": "kế hoạch",
    "cmms.unusual.breakdown": "yêu cầu sửa chữa",
    "cmms.work.order": "phiếu công việc",
}


RULES = {
    "cmms.schedule.trigger": "luật thời gian",
    "cmms.schedule.meter.reading": "luật thông số",
    "cmms.schedule.event": "luật sự kiện",
}


def refuse_second_import() -> None:
    """Nạp lại trả tài khoản, vai trò, người của Site về như site cũ và đưa phiếu đã xoá trở về."""
    if WorkOrder.objects.filter(legacy_id__isnull=False).exists():
        raise CommandError(
            "DB này đã nạp dữ liệu site cũ rồi. Lượt xuất mới thì nạp vào DB trống. Chỉ để thử, "
            "với đúng lượt xuất đó và DB chưa ai dùng, thì thêm --again."
        )


def refuse_unsafe_db(source: Source) -> None:
    refuse_native_records()
    refuse_touched_records()
    refuse_records_missing_from_export(source)


def refuse_native_records() -> None:
    """Có dữ liệu người dùng tự nhập thì dừng: nạp đè là lẫn hai nguồn, không gỡ ra được."""
    kinds: dict[str, Any] = {
        "phiếu công việc": WorkOrder.objects.all(),
        "yêu cầu sửa chữa": RepairRequest.objects.all(),
        "kế hoạch": MaintenancePlan.objects.all(),
        "lần đọc thông số": MeterReading.objects.all(),
        "thông số": Meter.objects.exclude(name=UNKNOWN),
        "tài sản": Asset.objects.exclude(code=PLACE_CODE),
    }
    found = [
        f"{count} {name}"
        for name, rows in kinds.items()
        if (count := rows.filter(legacy_id=None).count())
    ]
    if found:
        raise CommandError(
            f"DB đã có {', '.join(found)} không đến từ site cũ. Chỉ nạp vào DB trống hoặc DB chỉ "
            "chứa dữ liệu của site cũ."
        )


def refuse_touched_records() -> None:
    """Người dùng đã làm việc trên dữ liệu nạp vào thì nạp lại sẽ xoá mất việc của họ.

    Nhận ra bằng nhật ký, bình luận, file không có id cũ: mọi thao tác trên web đều để lại.
    """
    kinds = ContentType.objects.get_for_models(*(BY_NAME[name].target for name in MAIN)).values()
    touched = sum(
        rows.filter(legacy_id=None, content_type__in=kinds).count()
        for rows in (
            ChangeLog.objects.exclude(field=IMPORT_NOTE),
            Comment.objects.all(),
            Attachment.objects.all(),
        )
    )
    if touched:
        raise CommandError(
            f"Người dùng đã thao tác {touched} lần trên dữ liệu đã nạp; nạp lại sẽ ghi đè. "
            "Muốn nạp lại thì dùng DB trống."
        )


def refuse_records_missing_from_export(source: Source) -> None:
    for name, label in (MAIN | RULES).items():
        stored = set(
            BY_NAME[name]
            .target._base_manager.filter(legacy_id__isnull=False)
            .values_list("legacy_id", flat=True)
        )
        if gone := sorted(stored - source.rows(name).keys()):
            ids = ", ".join(map(str, gone[:SHOWN]))
            raise CommandError(
                f"DB có {len(gone)} {label} mà lượt xuất này không có (id cũ {ids}). "
                "Site cũ đã xoá chúng, hoặc đây là lượt xuất khác. Hãy nạp vào DB trống."
            )


def release_unique(model: str) -> None:
    """Hai bản ghi đổi mã, tên cho nhau giữa hai lần xuất thì ghi từng dòng sẽ vướng giá trị cũ
    của dòng kia."""
    spare = Concat(Value("~"), Cast(F("pk"), CharField()))
    if model == "hr.employee":
        Employee.objects.filter(legacy_id__isnull=False).update(user=None)
    elif model == "cmms.sites":
        Site.objects.filter(legacy_id__isnull=False).update(name=spare)
    elif model == "cmms.downtime.history":
        DowntimeHistory.objects.filter(legacy_id__isnull=False).delete()
    elif model == "cmms.work.order":
        WorkOrder.objects.filter(legacy_id__isnull=False).update(
            code=spare, repair_request=None, scheduled_for=None, source_event=None
        )
