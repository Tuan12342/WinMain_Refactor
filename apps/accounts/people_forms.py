from __future__ import annotations

from typing import Any

from apps.core.forms import AuditedModelForm

from .models import Department, Employee


class DepartmentForm(AuditedModelForm):
    def clean_parent(self) -> Department | None:
        parent: Department | None = self.cleaned_data["parent"]
        ancestor, seen = parent, set()
        while ancestor is not None and ancestor.pk not in seen:
            if ancestor.pk == self.instance.pk:
                self.add_error("parent", "Không chọn chính phòng/ban này hoặc cấp dưới của nó.")
                break
            seen.add(ancestor.pk)
            ancestor = ancestor.parent
        return parent


class EmployeeForm(AuditedModelForm):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            field: Any = self.fields["manager"]
            field.queryset = Employee.objects.exclude(pk=self.instance.pk)
