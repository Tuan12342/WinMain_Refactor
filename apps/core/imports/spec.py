"""Nhập CSV: khai báo cột được nhập. Chỉ thêm dòng mới, không sửa dòng đã có."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django import forms
from django.urls import reverse

from apps.core.crud.definition import find as find_catalog
from apps.core.forms import AuditedModelForm


@dataclass(frozen=True)
class ImportSpec:
    key: str
    title: str
    permission: str
    form_class: type[AuditedModelForm]
    """Mỗi dòng của file đi qua form này, nên mọi quy tắc nhập tay đều áp dụng."""
    back_url_name: str
    back_url_key: str
    note: str = ""
    prepare: Callable[[list[Any]], None] = lambda forms: None
    """Chạy trước dòng đầu, trong cùng transaction. Nhận form của mọi dòng, ví dụ để khoá trước."""

    @property
    def back_url(self) -> str:
        return reverse(self.back_url_name, args=[self.back_url_key])

    def columns(self) -> dict[str, str]:
        """Tên trường → tiêu đề cột."""
        fields: dict[str, Any] = getattr(self.form_class, "base_fields", {})
        first = [
            name for name in getattr(self.form_class, "field_order", None) or () if name in fields
        ]
        return {
            name: capitalize(str(fields[name].label or name))
            for name in dict.fromkeys([*first, *fields])
            if is_importable(fields[name])
        }

    def requires(self, name: str) -> bool:
        """Trường bắt buộc đã có giá trị mặc định thì file được phép không có cột đó."""
        field: Any = self.form_class.base_fields[name]
        return bool(field.required) and field.initial is None


def capitalize(text: str) -> str:
    return text[:1].upper() + text[1:]


def is_importable(field: Any) -> bool:
    """Bỏ ô chọn nhiều và ô chọn mà file CSV không có cách nào ghi rõ là dòng nào."""
    if isinstance(field, forms.ModelMultipleChoiceField):
        return False
    return not isinstance(field, forms.ModelChoiceField) or bool(match_fields(field))


def match_fields(field: Any) -> list[str]:
    """Các trường dùng để nhận ra bản ghi được nhắc tới, theo thứ tự ưu tiên."""
    names = {item.name for item in field.queryset.model._meta.fields}
    # Tên tài sản lặp lại rất nhiều, nên có tên đầy đủ thì không dò theo tên ngắn.
    options = (
        ("code", "username", "full_name") if "full_name" in names else ("code", "username", "name")
    )
    return [name for name in options if name in names]


_registry: dict[str, ImportSpec] = {}


def register_import(spec: ImportSpec) -> None:
    if spec.key in _registry or find_catalog(spec.key):
        raise ValueError(f"Nhập CSV {spec.key} khai báo hai lần")
    _registry[spec.key] = spec


def find_import(key: str) -> ImportSpec | None:
    """Danh mục nào sửa được trên màn hình thì cũng nhập được từ CSV."""
    if spec := _registry.get(key):
        return spec
    catalog = find_catalog(key)
    if catalog is None or not catalog.fields:
        return None
    return ImportSpec(
        key=key,
        title=catalog.noun,
        permission=catalog.permission("add"),
        form_class=catalog.build_form(),
        back_url_name="core:catalog_list",
        back_url_key=key,
    )
