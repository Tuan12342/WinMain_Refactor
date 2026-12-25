from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.assets.models import Asset
from apps.assets.services import lock_asset_tree
from apps.catalogs.models import Task, WorkOrderStatus
from apps.core.chatter.services import log_event
from apps.core.numbering import next_number

from .field_locks import is_locked
from .models import WorkOrder, WorkOrderTask
from .redaction import OTHER_SITE

if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.assets.models import Project

COUNTER = "work-order"


def format_code(number: int) -> str:
    """`WO` + 2 số năm + 5 số chạy liên tục, không quay về 1 khi sang năm (FR-030)."""
    return f"WO{timezone.localtime():%y}{number:05}"


def check_project(project: Project | None, asset: Asset) -> None:
    """Dự án của Site khác sẽ lộ tên cho người chỉ thấy tài sản này.

    Dự án của Site cha thì được: phiếu của Site con gắn được dự án đó và người ở Site con thấy tên
    dự án (người dùng chốt 2026-12-24). Dự án dùng chung thì gắn được vào mọi tài sản.
    """
    if project is None or project.is_shared:
        return
    root = project.site.root
    if root is None or not asset.path.startswith(root.path):
        raise ValidationError(f"Dự án “{project}” không thuộc Site của tài sản.")


def keeps_project(project: Project, branch: Asset, destination: Asset) -> bool:
    """Dự án còn hợp lệ với tài sản trong `branch` sau khi nhánh được chuyển vào `destination`."""
    if project.is_shared:
        return True
    root = project.site.root
    return root is not None and (
        destination.path.startswith(root.path) or root.path.startswith(branch.path)
    )


def release_projects(branch: Asset, destination: Asset, *, by: User) -> None:
    """Gỡ dự án không còn hợp lệ khỏi các phiếu của `branch`, sắp được chuyển vào `destination`.

    Gọi trong transaction đang giữ khoá cây. Nhật ký không ghi tên dự án vì người ở Site mới đọc.
    """
    found = WorkOrder.objects.filter(asset__path__startswith=branch.path, project__isnull=False)
    pks = list(found.values_list("pk", flat=True))
    # Khoá riêng bằng câu không nối bảng, lý do như ở `lock_work_order`.
    list(WorkOrder.objects.select_for_update().filter(pk__in=pks).order_by("pk"))
    now = timezone.now()
    for order in WorkOrder.objects.filter(pk__in=pks).select_related(
        "asset", "project__site__root"
    ):
        # Lúc chờ khoá, phiếu có thể vừa được chuyển sang tài sản ngoài nhánh.
        if order.project is None or not order.asset.path.startswith(branch.path):
            continue
        if keeps_project(order.project, branch, destination):
            continue
        # `updated_at` phải đổi để người đang mở phiếu biết nó vừa bị sửa.
        WorkOrder.objects.filter(pk=order.pk).update(project=None, updated_by=by, updated_at=now)
        log_event(order, "project", "Dự án", OTHER_SITE, "", by)


@transaction.atomic
def create_work_order(
    *, asset: Asset, name: str, status: int, by: User | None, **fields: Any
) -> WorkOrder:
    # Khoá cây để không ai xoá hay chuyển tài sản giữa chừng. Phải khoá trước bộ đếm: nhập CSV gọi
    # hàm này nhiều lần trong một transaction, khoá từng tài sản sau bộ đếm thì bị khoá chéo.
    lock_asset_tree()
    current = Asset.objects.filter(pk=asset.pk).first()
    if current is None:
        raise ValidationError("Tài sản vừa bị xoá ở phiên khác.")
    check_project(fields.get("project"), current)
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


def lock_work_order(pk: int, user: User | None = None) -> WorkOrder:
    """Đọc lại phiếu và giữ khoá tới hết transaction. Có `user` thì chỉ tìm trong phạm vi của họ.

    Không thấy thì ném `WorkOrder.DoesNotExist`.
    """
    # Khoá trước, đọc sau. Khoá bằng câu có nối bảng thì khi phiên khác vừa đổi trạng thái,
    # PostgreSQL thấy phép nối cũ không còn khớp và trả về như không có phiếu.
    WorkOrder.objects.select_for_update().get(pk=pk)
    orders = WorkOrder.objects.all() if user is None else WorkOrder.objects.visible_to(user)
    return orders.select_related("status", "asset").get(pk=pk)


def check_unlocked(order: WorkOrder, name: str) -> None:
    """Gọi khi đang giữ khoá của phiếu, vì trạng thái có thể vừa đổi ở phiên khác."""
    if is_locked(name, order.status.code):
        raise ValidationError(
            f"Phiếu đang ở trạng thái “{order.status}” nên phần này đã khoá, không sửa được."
        )


@transaction.atomic
def update_tasks_from_groups(wo: WorkOrder, *, by: User) -> int:
    """Thêm vào phiếu các công việc của những nhóm đã chọn, bỏ qua công việc đã có (FR-037)."""
    order = lock_work_order(wo.pk)
    check_unlocked(order, "task_groups")
    wanted = Task.objects.filter(groups__in=order.task_groups.all(), active=True).distinct()
    missing = list(wanted.exclude(pk__in=order.tasks.values("task")))
    WorkOrderTask.objects.bulk_create(
        WorkOrderTask(
            work_order=order,
            task=task,
            description=task.description,
            method=task.method,
            expected_results=task.expected_results,
            estimate_hours=task.estimate_hours,
            created_by=by,
            updated_by=by,
        )
        for task in missing
    )
    if missing:
        names = ", ".join(str(task) for task in missing)
        log_event(order, "tasks", "Công việc", "", f"Thêm từ nhóm: {names}", by)
    return len(missing)
