from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django import forms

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
