from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django import forms
from django.db.models import Q, QuerySet

if TYPE_CHECKING:
    from apps.accounts.models import User


def widget_class(widget: forms.Widget) -> str:
    if isinstance(widget, forms.CheckboxInput | forms.CheckboxSelectMultiple):
        return "form-check-input"
    if isinstance(widget, forms.Select):
        return "form-select"
    return "form-control"


class StyledFormMixin(forms.Form):
    """Gắn class của Tabler vào ô nhập, để template không phải biết loại widget."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", widget_class(field.widget))
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs["rows"] = 3


class AuditedModelForm(StyledFormMixin, forms.ModelForm):  # type: ignore[type-arg]
    """Form của bảng nghiệp vụ. Cần `user` để ghi ai tạo, ai sửa và để lọc ô chọn theo Site."""

    def __init__(self, *args: Any, user: User, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.user = user
        for field in self.fields.values():
            if hasattr(field, "scope_to"):
                field.scope_to(user)

    def save(self, commit: bool = True) -> Any:
        if self.instance.pk is None:
            self.instance.created_by = self.user
        self.instance.updated_by = self.user
        return super().save(commit)


class ActiveChoicesForm(AuditedModelForm):
    """Mục danh mục đã ngừng dùng chỉ còn chọn được nếu bản ghi đang dùng nó."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if isinstance(field, forms.ModelChoiceField) and has_active(field.queryset):
                current = getattr(self.instance, f"{name}_id", None)
                queryset: Any = field.queryset
                field.queryset = queryset.filter(Q(active=True) | Q(pk=current))


def has_active(queryset: QuerySet[Any] | None) -> bool:
    return queryset is not None and any(
        field.name == "active" for field in queryset.model._meta.fields
    )


def moment_input() -> forms.DateTimeInput:
    # Trình duyệt chỉ nhận đúng dạng ISO này cho datetime-local.
    return forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


def day_input() -> forms.DateInput:
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
