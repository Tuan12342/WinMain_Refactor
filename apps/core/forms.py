from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import Q, QuerySet
from django.utils import timezone

if TYPE_CHECKING:
    from apps.accounts.models import User


def widget_class(widget: forms.Widget) -> str:
    if isinstance(widget, forms.CheckboxInput | forms.CheckboxSelectMultiple):
        return "form-check-input"
    if isinstance(widget, forms.Select):
        return "form-select"
    return "form-control"


EARLIEST, LATEST = date(1900, 1, 1), date(2200, 12, 31)


def limit_years(field: forms.DateField | forms.DateTimeField) -> None:
    """Chặn năm gõ nhầm như 0001 hay 9999: đổi sang múi giờ khác thì vượt giới hạn, và một dòng
    như vậy làm hỏng cả danh sách. Cùng khoảng với `parse_day` của khung danh sách."""
    first, last = EARLIEST, LATEST
    if isinstance(field, forms.DateTimeField):
        first = timezone.make_aware(datetime.combine(EARLIEST, time.min))
        last = timezone.make_aware(datetime.combine(LATEST, time.max))
    field.validators = [
        *field.validators,
        MinValueValidator(first, "Năm phải từ 1900 trở đi."),
        MaxValueValidator(last, "Năm phải từ 2200 trở về trước."),
    ]
    given = field.widget.attrs.get("type")
    if given in {"date", "datetime-local"}:
        with_time = given == "datetime-local"
        field.widget.attrs["min"] = "1900-01-01" + ("T00:00" if with_time else "")
        field.widget.attrs["max"] = "2200-12-31" + ("T23:59" if with_time else "")


class StyledFormMixin(forms.Form):
    """Gắn class của Tabler vào ô nhập, để template không phải biết loại widget."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", widget_class(field.widget))
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs["rows"] = 3
            if isinstance(field, forms.DateField | forms.DateTimeField):
                limit_years(field)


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


def saved(form: Any) -> Any:
    """Bản ghi vừa lưu; None khi form sai hoặc dịch vụ từ chối, lỗi đã nằm trong form."""
    if not form.is_valid():
        return None
    try:
        return form.save()
    except ValidationError as error:
        form.add_error(None, error)
        return None


def trim_decimals(form: Any, *names: str) -> None:
    """Bỏ số 0 thừa ở phần lẻ: ô nhập hiện "8.000" thì dễ đọc nhầm thành tám nghìn."""
    for name in names:
        value = form.initial.get(name)
        if isinstance(value, Decimal):
            form.initial[name] = Decimal(f"{value.normalize():f}")
