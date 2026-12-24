from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.assets.models import Asset
from apps.assets.services import lock_asset_tree
from apps.catalogs.models import MaintenanceType
from apps.core.chatter.services import label_of, log_event, record_changes, snapshot
from apps.workorders.models import WorkOrderPart
from apps.workorders.services import create_work_order
from apps.workorders.statuses import FINISHED, Status

from .actions import CANCEL, CREATE_ORDER, SUBMIT, TO_DRAFT, Action, is_allowed
from .models import RepairRequest
from .notifications import notify_after_commit
from .states import State, is_locked

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.workorders.models import WorkOrder

UNPLANNED = 3
"""`MaintenanceType.code` của loại Đột xuất."""
REQUIRED = ("asset", "name", "arising_at", "detected_by", "error_type", "detail")
# Yêu cầu → phiếu. Vật tư và tài sản liên quan là bảng riêng nên chép ở dưới.
COPIED = {
    "priority": "priority",
    "error_type": "error_type",
    "assignee": "assignee",
    "planned_start": "planned_start",
    "planned_end": "planned_end",
    "downtime_from": "downtime_from",
    "downtime_to": "downtime_to",
    "detail": "overview",
    "guidance": "description",
}


@transaction.atomic
def create_request(*, by: User, **fields: Any) -> RepairRequest:
    """Tạo bản nháp."""
    # Cùng thứ tự khoá với phiếu: cây tài sản trước.
    lock_asset_tree()
    if not Asset.objects.filter(pk=fields["asset"].pk).exists():
        raise ValidationError("Tài sản vừa bị xoá ở phiên khác.")
    req = RepairRequest(created_by=by, updated_by=by, **fields)
    req.clean_fields()
    req.validate_constraints()
    req.save()
    return req


def lock_request(pk: int, user: User | None = None) -> RepairRequest:
    """Đọc lại yêu cầu và giữ khoá tới hết transaction. Có `user` thì chỉ tìm trong phạm vi của họ.

    Không thấy thì ném `RepairRequest.DoesNotExist`.
    """
    # Khoá bằng câu không nối bảng, lý do như ở `workorders.services.lock_work_order`.
    RepairRequest.objects.select_for_update().get(pk=pk)
    found = RepairRequest.objects.all() if user is None else RepairRequest.objects.visible_to(user)
    return found.select_related("asset").get(pk=pk)


def check_unlocked(req: RepairRequest, name: str) -> None:
    """Gọi khi đang giữ khoá của yêu cầu, vì trạng thái có thể vừa đổi ở phiên khác."""
    if is_locked(name, req.state):
        raise ValidationError(f"Yêu cầu đang ở “{req.state_badge}” nên phần này đã khoá.")


def submit(req: RepairRequest, *, by: User) -> None:
    with transaction.atomic():
        current = begin(req, SUBMIT, by)
        missing = [label_of(current, name) for name in REQUIRED if not getattr(current, name)]
        if missing:
            raise ValidationError(f"Nhập đủ trước khi gửi: {', '.join(missing)}.")
        finish(current, SUBMIT.target, by)


def back_to_draft(req: RepairRequest, *, by: User) -> None:
    with transaction.atomic():
        finish(begin(req, TO_DRAFT, by), TO_DRAFT.target, by)


def cancel(req: RepairRequest, *, by: User) -> None:
    with transaction.atomic():
        finish(begin(req, CANCEL, by), CANCEL.target, by)


@transaction.atomic
def create_work_order_from(req: RepairRequest, *, by: User) -> WorkOrder:
    """Sinh phiếu đột xuất chờ kiểm tra từ yêu cầu (FR-023)."""
    # Khoá cây trước khi khoá yêu cầu, vì `create_work_order` cũng cần khoá cây.
    lock_asset_tree()
    # Bấm hai lần: lần sau chờ ở đây rồi thấy yêu cầu không còn chờ duyệt.
    current = begin(req, CREATE_ORDER, by)
    order = create_work_order(
        asset=current.asset,
        name=current.name,
        status=Status.REQUESTED,
        by=by,
        maintenance_type=MaintenanceType.objects.get(code=UNPLANNED),
        repair_request=current,
        **{target: getattr(current, source) for source, target in COPIED.items()},
    )
    order.related_assets.set(current.related_assets.all())
    WorkOrderPart.objects.bulk_create(
        WorkOrderPart(
            work_order=order,
            part=line.part,
            quantity=line.quantity,
            price=line.price,
            uom=line.uom,
            usage=WorkOrderPart.Usage.PLANNED,
            created_by=by,
            updated_by=by,
        )
        for line in current.parts.select_related("part", "uom")
    )
    finish(current, CREATE_ORDER.target, by)
    log_event(current, "work_order", "Phiếu công việc", "", order.code, by)
    return order


def sync_from_work_order(wo: WorkOrder, *, by: User) -> None:
    """Phiếu vừa vào hoặc rời Hoàn thành, Huỷ: yêu cầu đóng hoặc mở lại theo (FR-024).

    Huỷ phiếu cũng đóng yêu cầu (người dùng chốt 2026-12-23).
    """
    if wo.repair_request_id is None:
        return
    current = lock_request(wo.repair_request_id)
    target = State.CLOSED if wo.status.code in FINISHED else State.REQUESTED
    if current.state != target:
        finish(current, target, by)


def release_from_work_order(wo: WorkOrder, *, by: User) -> None:
    """Phiếu sắp bị xoá: yêu cầu đang chờ phiếu đó thì trở lại chờ duyệt để tạo phiếu khác."""
    if wo.repair_request_id is None:
        return
    current = lock_request(wo.repair_request_id)
    if current.state == State.REQUESTED:
        finish(current, State.NEW, by)


RUN = {
    SUBMIT.key: submit,
    TO_DRAFT.key: back_to_draft,
    CANCEL.key: cancel,
    CREATE_ORDER.key: create_work_order_from,
}


def begin(req: RepairRequest, action: Action, by: User) -> RepairRequest:
    """Khoá yêu cầu rồi kiểm trạng thái và quyền trên bản vừa đọc lại."""
    current = lock_request(req.pk)
    if current.state != action.source:
        raise ValidationError(
            f"Yêu cầu đang ở “{current.state_badge}” nên không thực hiện được “{action.label}”."
        )
    if not is_allowed(action, current, by):
        raise PermissionDenied(f"Bạn không có quyền “{action.label}”.")
    return current


def finish(current: RepairRequest, target: State, by: User) -> None:
    before = snapshot(current, ("state",))
    current.state = target
    current.updated_by = by
    current.save(update_fields=["state", "updated_by", "updated_at"])
    record_changes(current, before, snapshot(current, ("state",)), by)
    transaction.on_commit(partial(notify_after_commit, current.pk), robust=True)
