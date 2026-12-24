"""Dựng form cho một dòng con và mô tả dòng đó cho nhật ký."""

from __future__ import annotations

from typing import Any

from django.http import Http404
from django.utils import timezone

from apps.core.lists.definition import Column
from apps.core.templatetags.lists import money

from .lines import SECTIONS, LineSection


def section_or_404(key: str) -> LineSection:
    if key not in SECTIONS:
        raise Http404
    return SECTIONS[key]


def make_form(section: LineSection, user: Any, instance: Any, data: Any = None, **kw: Any) -> Any:
    # Trên trang còn form phiếu với các ô cùng tên, nên id của ô phải có tiền tố.
    return section.form_class(data, instance=instance, user=user, auto_id=f"{section.key}_%s", **kw)


def filled_form(section: LineSection, user: Any, instance: Any, data: Any) -> Any:
    """Form chưa kiểm, giữ các ô đang nhập và điền sẵn theo mục danh mục vừa chọn."""
    typed = make_form(section, user, instance, data)
    initial = {
        name: field.widget.value_from_datadict(data, {}, name)
        for name, field in typed.fields.items()
    }
    source = typed.fields.get(section.source)
    chosen = str(initial.get(section.source) or "")
    known = source is not None and chosen.isascii() and chosen.isdigit() and len(chosen) < 19
    if known and (record := source.queryset.filter(pk=chosen).first()):
        initial |= {name: getattr(record, name) for name in section.fills}
    form = make_form(section, user, instance, initial=initial)
    # Danh mục vừa chọn xong; ô cần nhập tiếp theo là ô thường đứng sau nó.
    form.focus = next(
        name
        for name, field in form.fields.items()
        if name != section.source
        and "data-lookup" not in field.widget.attrs
        and not hasattr(field.widget, "lookup")
    )
    return form


def describe(section: LineSection, line: Any) -> str:
    """Nội dung một dòng cho nhật ký: tên cột và giá trị, bỏ cột trống và cột tính thêm."""
    first, *others = section.columns
    parts = [f"{column.label}: {shown(column, line)}" for column in others if shown(column, line)]
    return "; ".join([str(first.value(line)), *parts])


def shown(column: Column, line: Any) -> str:
    value = column.value(line)
    if value is None or value == "":
        return ""
    if column.kind == "money":
        return money(value)
    if column.kind == "datetime":
        return f"{timezone.localtime(value):%d-%m-%Y %H:%M}"
    return str(value)
