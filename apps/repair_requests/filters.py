from __future__ import annotations

from django_filters import ChoiceFilter

from apps.accounts.models import Employee
from apps.assets.models import Asset, ImportanceLevel
from apps.catalogs.models import ErrorType
from apps.core.lists.filters import ListFilterSet, choice_filter, text_filter

from .states import State


class RepairRequestFilterSet(ListFilterSet):
    """Các trường tìm của site cũ. Ngày phát sinh, ngày tạo nằm ở ô chọn khoảng ngày."""

    name = text_filter("name", "Tên")
    code = text_filter("code", "Mã")
    state = ChoiceFilter(field_name="state", label="Tình trạng", choices=State.choices)
    detected_by = choice_filter(
        "detected_by", "Người phát hiện", Employee.objects.all(), lookup="employees"
    )
    assignee = choice_filter(
        "assignee", "Người giải quyết", Employee.objects.all(), lookup="employees"
    )
    error_type = choice_filter("error_type", "Loại lỗi/mảng bảo trì", ErrorType.objects.all())
    asset = choice_filter("asset", "Tài sản", Asset.objects.all(), lookup="assets")
    asset_path = text_filter("asset__full_name", "Đường dẫn đầy đủ")
    asset_importance = choice_filter(
        "asset__importance", "Mức quan trọng (tài sản)", ImportanceLevel.objects.all()
    )
    email_recipients = choice_filter(
        "email_recipients",
        "Thông báo qua email",
        Employee.objects.all(),
        lookup="employees",
        method="filter_recipients",
    )

    def filter_recipients(self, items, name, people):  # type: ignore[no-untyped-def]
        """Lọc bằng truy vấn con: nối bảng nhiều–nhiều làm dòng bị lặp."""
        if not people:
            return items
        chosen = items.model.email_recipients.through.objects.filter(employee__in=people)
        return items.filter(pk__in=chosen.values("repairrequest"))
