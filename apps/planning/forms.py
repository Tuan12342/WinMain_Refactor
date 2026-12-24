from __future__ import annotations

from typing import Any

from django.db.models import Q

from apps.accounts.models import Employee
from apps.assets.fields import ScopedModelMultipleChoiceField
from apps.assets.models import Asset
from apps.core.lists.lookups import LookupSelectMultiple
from apps.workorders.form_base import RelatedAssetsMixin

from .form_base import CONTENT, CONTENT_WIDGETS, ContentForm
from .models import MaintenancePlan

FORM_ID = "plan-form"


class PlanForm(RelatedAssetsMixin, ContentForm):
    related_assets = ScopedModelMultipleChoiceField(
        Asset.objects.all(),
        label="Tài sản liên quan",
        required=False,
        widget=LookupSelectMultiple("assets"),
    )

    class Meta:
        model = MaintenancePlan
        fields = (
            "name",
            "code",
            "asset",
            "related_assets",
            *CONTENT,
            "email_recipients",
            "admin_note",
        )
        widgets = CONTENT_WIDGETS | {"email_recipients": LookupSelectMultiple("active-employees")}

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        people: Any = self.fields["email_recipients"]
        chosen = self.instance.email_recipients.values("pk")
        people.queryset = Employee.objects.filter(Q(active=True) | Q(pk__in=chosen))
        for field in self.fields.values():
            # Ô nhập nằm rải ở các tab, ngoài thẻ <form>, vì tab vật tư có form riêng.
            field.widget.attrs["form"] = FORM_ID


class PlanCreateForm(ContentForm):
    """Vài ô đủ để có kế hoạch; phần còn lại điền ở trang kế hoạch."""

    class Meta:
        model = MaintenancePlan
        fields = ("name", "code", "asset", *CONTENT)
        widgets = CONTENT_WIDGETS
