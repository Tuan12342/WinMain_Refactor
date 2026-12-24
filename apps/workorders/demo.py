"""5.000 phiếu mẫu cho `seed_demo`. Sinh theo số thứ tự nên lần nào cũng như nhau."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.db import connection

from apps.accounts.models import Employee, User
from apps.assets.models import Asset, Project, Site
from apps.catalogs import models as catalogs

from .models import WorkOrder, WorkOrderCost, WorkOrderPart
from .services import COUNTER
from .statuses import FINISHED, Status, start_of_today

COUNT = 5000
# Phần lớn phiếu đã đóng, như dữ liệu thật của site cũ.
STATUS_CYCLE = (Status.DONE,) * 13 + (
    Status.OPEN,
    Status.OPEN,
    Status.IN_PROGRESS,
    Status.REQUESTED,
    Status.DRAFT,
    Status.CANCELLED,
    Status.WAITING_CLOSE,
)
JOBS = (
    "Thay dầu hộp số",
    "Kiểm tra vòng bi",
    "Vệ sinh lọc bụi",
    "Căn chỉnh băng tải",
    "Đo độ rung động cơ",
    "Thay gioăng bơm",
    "Bảo dưỡng tủ điện",
)
CATALOGS: tuple[tuple[Any, tuple[str, ...]], ...] = (
    (catalogs.ErrorType, ("Phần cơ khí", "Phần điện", "Bôi trơn", "Tự động hoá")),
    (catalogs.ErrorLevel, ("Nhẹ", "Trung bình", "Nặng")),
    (catalogs.DowntimeType, ("Dừng có kế hoạch", "Dừng sự cố")),
    (catalogs.WorkOrderType, ("Sửa chữa nhỏ", "Đại tu")),
    (catalogs.Partner, ("Công ty Thiết bị A", "Công ty Dịch vụ B")),
    (catalogs.Part, ("Vòng bi 6205", "Dầu Shell 46", "Dây curoa B52")),
)


def create_catalogs(by: User) -> dict[Any, list[Any]]:
    created = {
        model: model.objects.bulk_create(
            model(name=f"{name} (mẫu)", created_by=by, updated_by=by) for name in names
        )
        for model, names in CATALOGS
    }
    created[catalogs.Priority] = catalogs.Priority.objects.bulk_create(
        catalogs.Priority(name=f"{name} (mẫu)", value=value, created_by=by, updated_by=by)
        for value, name in enumerate(("Khẩn cấp", "Cao", "Bình thường"))
    )
    return created


def create_work_orders(by: User) -> int:
    """Phải gọi bên trong transaction."""
    lists = create_catalogs(by)
    statuses = {item.code: item for item in catalogs.WorkOrderStatus.objects.all()}
    lists[catalogs.MaintenanceType] = list(catalogs.MaintenanceType.objects.all())
    lists[Employee] = [*Employee.objects.filter(user__username__startswith="mau."), None]
    lists[User] = [*User.objects.filter(username__startswith="mau.", is_active=True), None]
    sites = Site.objects.filter(root__isnull=False).select_related("root")
    projects = Project.objects.bulk_create(
        Project(name=f"Dự án {site.name}", site=site, created_by=by, updated_by=by)
        for site in sites
    )
    project_of = {project.site.root.path: project for project in projects if project.site.root}
    assets = list(Asset.objects.filter(depth__gte=4))

    def pick(model: Any, number: int) -> Any:
        return lists[model][number % len(lists[model])]

    first = reserve_numbers(COUNT)
    today = start_of_today()
    orders = []
    for index in range(COUNT):
        asset = assets[index * 37 % len(assets)]
        code = STATUS_CYCLE[index * 7 % len(STATUS_CYCLE)]
        # Phiếu mới gần hôm nay, phiếu cũ trải ngược về trước khoảng ba năm.
        start = today + timedelta(days=30 - (COUNT - index) // 5, hours=7 + index % 9)
        end = start + timedelta(hours=4 + index % 60)
        started = code in {Status.DONE, Status.IN_PROGRESS, Status.WAITING_CLOSE}
        orders.append(
            WorkOrder(
                code=f"WO{start:%y}{first + index:05}",
                name=f"{JOBS[index % len(JOBS)]} (mẫu {index + 1})",
                asset=asset,
                status=statuses[code],
                progress=100 if code == Status.DONE else 0,
                maintenance_type=pick(catalogs.MaintenanceType, index),
                priority=pick(catalogs.Priority, index // 2),
                error_type=pick(catalogs.ErrorType, index // 3),
                error_level=pick(catalogs.ErrorLevel, index // 5),
                downtime_type=pick(catalogs.DowntimeType, index // 7),
                work_order_type=pick(catalogs.WorkOrderType, index // 11),
                supplier=pick(catalogs.Partner, index // 13),
                project=project_of.get(asset.path[: Asset.steplen]) if index % 4 else None,
                assignee=pick(Employee, index),
                approver=pick(User, index // 3),
                planned_start=start if index % 50 else None,
                planned_end=end if index % 50 else None,
                actual_start=start if started else None,
                actual_end=end if started and code in FINISHED else None,
                generated_open=code == Status.OPEN and index % 2 == 0,
                created_by=by,
                updated_by=by,
            )
        )
    WorkOrder.objects.bulk_create(orders, batch_size=1000)
    WorkOrderPart.objects.bulk_create(
        (
            WorkOrderPart(
                work_order=order,
                part=pick(catalogs.Part, index),
                quantity=1 + index % 4,
                actual_quantity=index % 5,
                price=Decimal(50000 + index % 20 * 10000),
            )
            for index, order in enumerate(orders * 2)
        ),
        batch_size=2000,
    )
    WorkOrderCost.objects.bulk_create(
        (
            WorkOrderCost(
                work_order=order,
                name="Thuê ngoài",
                estimated_quantity=1,
                estimated_price=500000,
                actual_quantity=1,
                actual_price=450000,
            )
            for order in orders[::3]
        ),
        batch_size=2000,
    )
    return len(orders)


def reserve_numbers(count: int) -> int:
    """Giữ một dải số liền nhau, trả số đầu tiên."""
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO core_documentcounter (key, last_value) VALUES (%s, %s) "
            "ON CONFLICT (key) DO UPDATE SET last_value = core_documentcounter.last_value + %s "
            "RETURNING last_value",
            [COUNTER, count, count],
        )
        return int(cursor.fetchone()[0]) - count + 1
