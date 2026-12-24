from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import Q, QuerySet

from apps.accounts.models import Department, Employee, User
from apps.assets.models import Asset, AssetCategory, ImportanceLevel, LocationCode, Project
from apps.catalogs import models as catalogs
from apps.core.lists.filters import ListFilterSet, choice_filter, text_filter
from apps.planning.models import MaintenancePlan

from .models import WorkOrder


def people_on_orders(user: Any) -> QuerySet[User]:
    """Người nghiệm thu, người tạo của các phiếu `user` thấy; không lộ tài khoản khác."""
    orders = WorkOrder.objects.visible_to(user).order_by()
    return User.objects.filter(
        Q(pk__in=orders.values("approver")) | Q(pk__in=orders.values("created_by"))
    ).order_by("last_name", "first_name", "username")


class WorkOrderFilterSet(ListFilterSet):
    """Các trường tìm của site cũ. Hai trường ngày nằm ở ô chọn khoảng ngày của khung danh sách."""

    code = text_filter("code", "Mã phiếu")
    name = text_filter("name", "Tên phiếu")
    status = choice_filter("status", "Trạng thái", catalogs.WorkOrderStatus.objects.all())
    assignee = choice_filter(
        "assignee", "Người giải quyết", Employee.objects.all(), lookup="employees"
    )
    approver = choice_filter("approver", "Người nghiệm thu", User.objects.all(), lookup="users")
    created_by = choice_filter("created_by", "Người tạo", User.objects.all(), lookup="users")
    maintenance_type = choice_filter(
        "maintenance_type", "Loại bảo trì", catalogs.MaintenanceType.objects.all()
    )
    priority = choice_filter("priority", "Độ ưu tiên", catalogs.Priority.objects.all())
    error_type = choice_filter(
        "error_type", "Loại lỗi/mảng bảo trì", catalogs.ErrorType.objects.all()
    )
    downtime_type = choice_filter(
        "downtime_type", "Loại ngừng máy", catalogs.DowntimeType.objects.all()
    )
    work_order_type = choice_filter(
        "work_order_type", "Loại WO", catalogs.WorkOrderType.objects.all()
    )
    project = choice_filter("project", "Dự án", Project.objects.all(), lookup="projects")
    supplier = choice_filter(
        "supplier", "Nhà cung cấp", catalogs.Partner.objects.all(), lookup="partners"
    )
    plan = choice_filter(
        "plan", "Kế hoạch", MaintenancePlan.objects.all(), lookup="maintenance-plans"
    )
    asset = choice_filter("asset", "Tài sản", Asset.objects.all(), lookup="assets")
    asset_name = text_filter("asset__name", "Tên tài sản")
    asset_code = text_filter("asset__code", "Mã tài sản")
    asset_path = text_filter("asset__full_name", "Đường dẫn đầy đủ")
    asset_parent = choice_filter(
        "asset", "Tài sản cha", Asset.objects.all(), lookup="assets", method="filter_parent"
    )
    asset_importance = choice_filter(
        "asset__importance", "Mức quan trọng (tài sản)", ImportanceLevel.objects.all()
    )
    asset_location = choice_filter(
        "asset__location_code",
        "Mã vị trí tài sản",
        LocationCode.objects.all(),
        lookup="location-codes",
    )
    asset_department = choice_filter(
        "asset__managing_department",
        "Bộ phận quản lý/sử dụng",
        Department.objects.all(),
        lookup="departments",
    )
    asset_category = choice_filter(
        "asset__category", "Nhóm tài sản", AssetCategory.objects.order_by("path")
    )
    asset_partner = choice_filter(
        "asset__partner",
        "Đối tác của tài sản",
        catalogs.Partner.objects.all(),
        lookup="partners",
    )

    def get_form_class(self) -> type[forms.Form]:
        """Ô chọn in ra tên của mã đang chọn, nên mã gõ thẳng vào URL cũng phải theo phạm vi."""
        for name in ("approver", "created_by"):
            self.filters[name].field.queryset = people_on_orders(self.user)
        return super().get_form_class()

    def filter_parent(self, items, name, parents):  # type: ignore[no-untyped-def]
        """Phiếu của các tài sản nằm ngay dưới tài sản được chọn."""
        if not parents:
            return items
        tree: Any = Asset.objects
        children = [child.pk for parent in parents for child in tree.get_children(parent)]
        return items.filter(asset__in=children)
