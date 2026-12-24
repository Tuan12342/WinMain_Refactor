from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from django_filters import ChoiceFilter

from apps.accounts.models import Employee, User
from apps.assets.models import Asset, Project
from apps.catalogs import models as catalogs
from apps.core.lists.filters import ListFilterSet, choice_filter, text_filter

from .models import GenerationLog, MaintenancePlan


def approvers_on_plans(user: Any) -> QuerySet[User]:
    """Người nghiệm thu của các kế hoạch `user` thấy; không lộ tài khoản khác."""
    plans = MaintenancePlan.objects.visible_to(user).order_by().values("approver")
    return User.objects.filter(pk__in=plans).order_by("last_name", "first_name", "username")


class PlanFilterSet(ListFilterSet):
    name = text_filter("name", "Tên")
    code = text_filter("code", "Mã")
    asset = choice_filter("asset", "Tài sản", Asset.objects.all(), lookup="assets")
    asset_path = text_filter("asset__full_name", "Đường dẫn đầy đủ")
    project = choice_filter("project", "Dự án", Project.objects.all(), lookup="projects")
    work_order_type = choice_filter(
        "work_order_type", "Loại WO", catalogs.WorkOrderType.objects.all()
    )
    priority = choice_filter("priority", "Độ ưu tiên", catalogs.Priority.objects.all())
    error_type = choice_filter(
        "error_type", "Loại lỗi/mảng bảo trì", catalogs.ErrorType.objects.all()
    )
    assignee = choice_filter(
        "assignee", "Người giải quyết", Employee.objects.all(), lookup="employees"
    )
    approver = choice_filter("approver", "Người nghiệm thu", User.objects.all())
    approved = ChoiceFilter(
        field_name="approved",
        label="Phê duyệt",
        choices=[("True", "Đã duyệt"), ("False", "Chưa duyệt")],
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.filters["approver"].field.queryset = approvers_on_plans(self.user)


class GenerationLogFilterSet(ListFilterSet):
    plan = choice_filter(
        "plan", "Kế hoạch", MaintenancePlan.objects.all(), lookup="maintenance-plans"
    )
    rule_name = text_filter("rule_name", "Luật")
    kind = ChoiceFilter(field_name="kind", label="Loại luật", choices=GenerationLog.Kind.choices)
    result = ChoiceFilter(
        field_name="result", label="Kết quả", choices=GenerationLog.Result.choices
    )
