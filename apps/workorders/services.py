from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.catalogs.models import WorkOrderStatus
from apps.core.numbering import next_number

from .models import WorkOrder

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.assets.models import Asset, Project

COUNTER = "work-order"


def format_code(number: int) -> str:
    """`WO` + 2 số năm + 5 số chạy liên tục, không quay về 1 khi sang năm (FR-030)."""
    return f"WO{timezone.localtime():%y}{number:05}"


def check_project(project: Project | None, asset: Asset) -> None:
    """Dự án của Site khác sẽ lộ tên cho người chỉ thấy tài sản này."""
    if project is None:
        return
    root = project.site.root
    if root is None or not asset.path.startswith(root.path):
        raise ValidationError(f"Dự án “{project}” không thuộc Site của tài sản.")


@transaction.atomic
def create_work_order(
    *, asset: Asset, name: str, status: int, by: User | None, **fields: Any
) -> WorkOrder:
    check_project(fields.get("project"), asset)
    work_order = WorkOrder(
        asset=asset,
        name=name,
        status=WorkOrderStatus.objects.get(code=status),
        created_by=by,
        updated_by=by,
        **fields,
    )
    work_order.clean_fields(exclude=["code"])
    work_order.validate_constraints()
    work_order.code = format_code(next_number(COUNTER))
    work_order.save()
    return work_order
