"""Xoá phiếu lập nhầm hoặc sinh thừa."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.assets.services import lock_asset_tree
from apps.core.chatter.services import delete_chatter
from apps.core.files import delete_files
from apps.planning.follow_ups import order_finished
from apps.repair_requests.services import release_from_work_order

from .models import DowntimeHistory, WorkOrder
from .services import lock_work_order
from .statuses import Status

if TYPE_CHECKING:
    from apps.accounts.models import User


def may_delete(order: WorkOrder, user: User) -> bool:
    """Phiếu đã hoàn thành là lịch sử bảo trì nên không xoá được; muốn bỏ thì mở lại rồi huỷ."""
    return order.status.code != Status.DONE and user.has_perm("workorders.delete_workorder")


@transaction.atomic
def delete_work_order(wo: WorkOrder, *, by: User) -> None:
    if not by.has_perm("workorders.delete_workorder"):
        raise PermissionDenied("Bạn không có quyền xoá phiếu.")
    lock_asset_tree()
    try:
        order = lock_work_order(wo.pk, by)
    except WorkOrder.DoesNotExist as error:
        raise ValidationError("Phiếu không còn, hoặc nằm ngoài Site của bạn.") from error
    if order.status.code == Status.DONE:
        raise ValidationError("Phiếu đã hoàn thành là lịch sử bảo trì nên không xoá được.")
    release_from_work_order(order, by=by)
    # Luật động đang chờ phiếu này thì tính tiếp từ lúc xoá.
    order_finished(order, timezone.now())
    # Chỉ còn dòng đã bị huỷ hiệu lực: phiếu từng hoàn thành rồi được mở lại.
    DowntimeHistory.objects.filter(work_order=order).delete()
    files = delete_chatter(order) + ([str(order.image.name)] if order.image else [])
    order.delete()
    transaction.on_commit(partial(delete_files, files), robust=True)
