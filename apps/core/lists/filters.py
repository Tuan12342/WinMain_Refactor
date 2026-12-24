"""Các loại bộ lọc dùng trong FilterSet của danh sách."""

from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import QuerySet
from django_filters import CharFilter, FilterSet, ModelMultipleChoiceFilter

from apps.core.forms import StyledFormMixin

from .lookups import LookupSelectMultiple


class ListFilterSet(FilterSet):
    """Ô chọn có phạm vi Site chỉ nhận bản ghi người xem được thấy."""

    def __init__(self, *args: Any, user: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.user = user

    def get_form_class(self) -> type[forms.Form]:
        fields = {name: item.field for name, item in self.filters.items()}
        for field in fields.values():
            if hasattr(getattr(field, "queryset", None), "visible_to"):
                field.queryset = field.queryset.visible_to(self.user)
        return type("FilterForm", (StyledFormMixin,), fields)


def text_filter(field: str, label: str) -> CharFilter:
    return CharFilter(field, lookup_expr="unaccent__icontains", label=label)


def choice_filter(
    field: str, label: str, queryset: QuerySet[Any], lookup: str = "", **kwargs: Any
) -> ModelMultipleChoiceFilter:
    """Chọn được nhiều giá trị. Có `lookup` thì tìm trên máy chủ, không thì liệt kê hết."""
    widget: Any = (
        LookupSelectMultiple(lookup)
        if lookup
        else forms.SelectMultiple(attrs={"data-choices": True})
    )
    return ModelMultipleChoiceFilter(
        field_name=field,
        label=label,
        queryset=queryset,
        widget=widget,
        # Chỉ lọc theo khoá ngoại nên không có dòng trùng; DISTINCT làm sai phép cộng của nhóm.
        distinct=False,
        **kwargs,
    )
