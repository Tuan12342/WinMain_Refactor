from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.assets.fields import ScopedModelChoiceField
from apps.assets.models import Asset, Project
from apps.core.forms import AuditedModelForm

from .models import WorkOrder
from .services import check_project, create_work_order
from .statuses import Status


class WorkOrderDraftForm(AuditedModelForm):
    """Các trường của phiếu nháp."""

    asset = ScopedModelChoiceField(Asset.objects.all(), label="Tài sản")
    project = ScopedModelChoiceField(Project.objects.all(), label="Dự án", required=False)

    class Meta:
        model = WorkOrder
        fields = (
            "name",
            "asset",
            "maintenance_type",
            "priority",
            "error_type",
            "error_level",
            "work_order_type",
            "downtime_type",
            "project",
            "assignee",
            "approver",
            "supplier",
            "planned_start",
            "planned_end",
            "overview",
            "description",
        )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        approver: Any = self.fields["approver"]
        approver.queryset = User.objects.filter(is_active=True)

    def clean(self) -> dict[str, Any]:
        data = super().clean() or self.cleaned_data
        start, end = data.get("planned_start"), data.get("planned_end")
        if start and end and end < start:
            raise ValidationError("Ngày kết thúc dự kiến phải sau ngày bắt đầu.")
        if asset := data.get("asset"):
            check_project(data.get("project"), asset)
        return data

    def save(self, commit: bool = True) -> WorkOrder:
        return create_work_order(status=Status.DRAFT, by=self.user, **self.cleaned_data)
